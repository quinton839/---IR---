/**
 * 華菱冷氣 Tuya LZ77 Base64 壓縮轉譯節點
 * 輸入: msg.payload 為 21 Byte 數值陣列 (由前一個節點產生)
 * 輸出: msg.payload 為 Base64 編碼字串 (送給 Zigbee2MQTT)
 */

let bytes = msg.payload;
if (!Array.isArray(bytes) || bytes.length !== 21) {
    // 如果不是我們預期的 21 Byte 陣列，直接放行或丟棄
    return msg; 
}

// 物理時脈基準 (微秒)
const HEADER_MARK = 8370;
const HEADER_SPACE = 4500;
const BIT_MARK = 600;
const ZERO_SPACE = 600;
const ONE_SPACE = 1730;
const GAP_SPACE = 8370; // 區塊分隔空檔
const END_SPACE = 10000; // 最後的長靜音 (保證長度為偶數)

let raw_timings = [];

// 1. 寫入前導碼 (Preamble)
raw_timings.push(HEADER_MARK, HEADER_SPACE);

// 輔助函數：將 Byte 陣列轉為波形並推入
function appendBytes(byteArr) {
    for (let i = 0; i < byteArr.length; i++) {
        let val = byteArr[i];
        for (let bitIdx = 0; bitIdx < 8; bitIdx++) {
            let bit = (val >> bitIdx) & 1;
            raw_timings.push(BIT_MARK);
            raw_timings.push(bit === 1 ? ONE_SPACE : ZERO_SPACE);
        }
    }
}

// 2. 轉換三個區塊並插入分隔符號
// 區塊 A (Bytes 0~5)
appendBytes(bytes.slice(0, 6));
raw_timings.push(BIT_MARK, GAP_SPACE);

// 區塊 B (Bytes 6~13)
appendBytes(bytes.slice(6, 14));
raw_timings.push(BIT_MARK, GAP_SPACE);

// 區塊 C (Bytes 14~20)
appendBytes(bytes.slice(14, 21));

// 3. 寫入結束標記 (Stop Mark)
raw_timings.push(BIT_MARK);

// 4. 自動補齊最後一個長靜音，滿足 Tuya 對偶數的需求
if (raw_timings.length % 2 !== 0) {
    raw_timings.push(END_SPACE);
}

// ==========================================
// 5. Tuya LZ77 串流壓縮演算法
// ==========================================
// 將微秒整數陣列打包成 16-bit 小端序 (Little-Endian)
let byte_stream = [];
for (let i = 0; i < raw_timings.length; i++) {
    let val = raw_timings[i];
    byte_stream.push(val & 0xFF);
    byte_stream.push((val >> 8) & 0xFF);
}

let compressed = [];
let i = 0;
let literals = [];

function flush_literals() {
    while (literals.length > 0) {
        let chunk = literals.slice(0, 32);
        literals = literals.slice(32);
        let header = 0 | (chunk.length - 1);
        compressed.push(header);
        for (let c of chunk) compressed.push(c);
    }
}

while (i < byte_stream.length) {
    let match_len = 0;
    let match_dist = 0;
    let window_start = Math.max(0, i - 8192); // 8kB 滑動視窗

    for (let j = window_start; j < i; j++) {
        let k = 0;
        while (
            i + k < byte_stream.length &&
            byte_stream[j + (k % (i - j))] === byte_stream[i + k] &&
            k < 264
        ) {
            k++;
        }
        if (k > match_len) {
            match_len = k;
            match_dist = i - j;
        }
    }

    if (match_len >= 3) {
        flush_literals();
        let d_val = match_dist - 1;
        let d_high = (d_val >> 8) & 0b11111;
        let d_low = d_val & 0xFF;

        if (match_len <= 8) {
            let l_code = match_len - 2;
            let header = (l_code << 5) | d_high;
            compressed.push(header, d_low);
        } else {
            let l_code = 7;
            let header = (l_code << 5) | d_high;
            compressed.push(header, match_len - 9, d_low);
        }
        i += match_len;
    } else {
        literals.push(byte_stream[i]);
        i++;
        if (literals.length === 32) {
            flush_literals();
        }
    }
}

flush_literals();

// 6. 最終 Base64 封裝輸出
let buf = Buffer.from(compressed);
msg.payload = buf.toString('base64');
return msg;

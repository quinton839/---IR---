import csv
import os
import base64
import struct

def decode_hawrin_unified(input_csv, output_log, output_format="HEX"):
    """
    解碼華菱紅外線數據，並在同一個 LOG 內完成三封包並排對齊。
    
    參數:
      input_csv: 來源 CSV 檔案路徑
      output_log: 輸出 LOG 檔案路徑
      output_format: "HEX" 或 "BIT" (每 8 位自動空一格)
    """
    output_format = output_format.upper()
    if output_format not in ["HEX", "BIT"]:
        print("[錯誤] output_format 必須是 'HEX' 或 'BIT'")
        return

    if not os.path.exists(input_csv):
        print(f"[錯誤] 找不到檔案：{input_csv}")
        return

    with open(input_csv, 'r', encoding='utf-8-sig') as f_in, \
         open(output_log, 'w', encoding='utf-8') as f_out:

        reader = csv.reader(f_in)
        
        for row_idx, row in enumerate(reader):
            try:
                timings = [int(x.strip()) for x in row if x.strip()]
            except ValueError:
                continue
                
            if not timings:
                continue

            frames = []
            current_bits = []
            
            # 略過第一組前導碼 (引導信號)，直接從 Index 2 開始
            for i in range(2, len(timings), 2):
                mark = timings[i]
                space = timings[i+1] if i+1 < len(timings) else 10000
                
                # 靜默時間 < 4000 判定為資料位元
                if space < 4000:
                    bit = 1 if space > 1000 else 0
                    current_bits.append(bit)
                
                # 基於你真實紀錄中的長靜音（~8371）進行切割，門檻值 > 8000
                if space > 8000:
                    frames.append(current_bits)
                    current_bits = []
                    
            if current_bits:
                 frames.append(current_bits)
                 
            frame_outputs = []
            for bits in frames:
                # 自動補齊 8 的倍數
                while len(bits) % 8 != 0:
                     bits.append(0)
                     
                if output_format == "HEX":
                    hex_bytes = []
                    for b in range(0, len(bits), 8):
                        byte_chunk = bits[b:b+8]
                        byte_val = 0
                        # LSB First 轉碼
                        for bit_idx, bit_val in enumerate(byte_chunk):
                            byte_val |= (bit_val << bit_idx)
                        hex_bytes.append(f"{byte_val:02X}")
                    frame_outputs.append(" ".join(hex_bytes))
                    
                elif output_format == "BIT":
                    bit_blocks = []
                    for b in range(0, len(bits), 8):
                        byte_chunk = bits[b:b+8]
                        bit_blocks.append("".join(str(x) for x in byte_chunk[::-1]))
                    frame_outputs.append(" ".join(bit_blocks))
            
            # 將三個區塊用「 | 」隔開，一筆紀錄整齊輸出一行
            line_output = f"[{row_idx + 1:02d}] " + " | ".join(frame_outputs) + "\n"
            f_out.write(line_output)
            
    print(f"[成功] 解碼完成！已將 {output_format} 格式結果儲存至：{output_log}")


def tuya_lz77_decompress(compressed_bytes):
    """
    實作 Tuya 特規 LZ77 解壓縮演算法，將壓縮的 byte 流還原為二進位流。
    """
    decompressed = bytearray()
    i = 0
    while i < len(compressed_bytes):
        header = compressed_bytes[i]
        i += 1
        l_code = (header >> 5) & 0x07
        if l_code == 0:
            # Literal 區塊
            length = (header & 0x1F) + 1
            decompressed.extend(compressed_bytes[i : i + length])
            i += length
        else:
            # Match 區塊
            d_high = header & 0x1F
            if l_code < 7:
                match_len = l_code + 2
                d_low = compressed_bytes[i]
                i += 1
            else:
                match_len = compressed_bytes[i] + 9
                i += 1
                d_low = compressed_bytes[i]
                i += 1
            
            d_val = (d_high << 8) | d_low
            match_dist = d_val + 1
            
            for _ in range(match_len):
                back_idx = len(decompressed) - match_dist
                decompressed.append(decompressed[back_idx])
                
    return decompressed


def tuya_base64_to_raw_timings(base64_str):
    """
    將塗鴉 Base64 字串還原為紅外線實體微秒波形 (RAW TIMINGS)。
    """
    compressed_bytes = base64.b64decode(base64_str)
    decompressed_bytes = tuya_lz77_decompress(compressed_bytes)
    
    # 依 Little-Endian 16-bit 無符號整數解包
    raw_timings = []
    for offset in range(0, len(decompressed_bytes), 2):
        if offset + 1 < len(decompressed_bytes):
            val = struct.unpack("<H", decompressed_bytes[offset:offset+2])[0]
            raw_timings.append(val)
    return raw_timings


def decode_tuya_base64_file(input_file, output_log, output_format="HEX"):
    """
    從檔案中讀取塗鴉 Base64 資料，批量還原並輸出為 HEX 或 BIT 格式的對齊 LOG。
    """
    output_format = output_format.upper()
    if output_format not in ["HEX", "BIT"]:
        print("[錯誤] output_format 必須是 'HEX' 或 'BIT'")
        return

    if not os.path.exists(input_file):
        print(f"[錯誤] 找不到檔案：{input_file}")
        return

    with open(input_file, 'r', encoding='utf-8') as f_in, \
         open(output_log, 'w', encoding='utf-8') as f_out:

        row_idx = 0
        for line in f_in:
            line = line.strip()
            if not line:
                continue
                
            # 簡單過濾：僅處理長度大於 50 且不含逗號/空格的合法 Base64 候選行
            if len(line) < 50 or "," in line or " " in line:
                continue
                
            try:
                timings = tuya_base64_to_raw_timings(line)
            except Exception:
                continue
                
            if not timings:
                continue

            # 如果 timings 長度是偶數，說明結尾是補齊用的靜音，將其切掉，維持奇數長度以防解出多餘 00 位元組
            if len(timings) % 2 == 0:
                timings = timings[:-1]

            frames = []
            current_bits = []
            
            # 略過第一組前導碼，直接從 Index 2 開始
            for i in range(2, len(timings), 2):
                mark = timings[i]
                space = timings[i+1] if i+1 < len(timings) else 10000
                
                # 靜默時間 < 4000 判定為資料位元
                if space < 4000:
                    bit = 1 if space > 1000 else 0
                    current_bits.append(bit)
                
                # 依據長靜音 (>8000μs) 切割區塊
                if space > 8000:
                    frames.append(current_bits)
                    current_bits = []
                    
            if current_bits:
                 frames.append(current_bits)
                 
            frame_outputs = []
            for bits in frames:
                # 自動補齊 8 的倍數
                while len(bits) % 8 != 0:
                     bits.append(0)
                     
                if output_format == "HEX":
                    hex_bytes = []
                    for b in range(0, len(bits), 8):
                        byte_chunk = bits[b:b+8]
                        byte_val = 0
                        # LSB First 轉碼
                        for bit_idx, bit_val in enumerate(byte_chunk):
                            byte_val |= (bit_val << bit_idx)
                        hex_bytes.append(f"{byte_val:02X}")
                    frame_outputs.append(" ".join(hex_bytes))
                    
                elif output_format == "BIT":
                    bit_blocks = []
                    for b in range(0, len(bits), 8):
                        byte_chunk = bits[b:b+8]
                        bit_blocks.append("".join(str(x) for x in byte_chunk[::-1]))
                    frame_outputs.append(" ".join(bit_blocks))
            
            row_idx += 1
            line_output = f"[{row_idx:02d}] " + " | ".join(frame_outputs) + "\n"
            f_out.write(line_output)
            
    print(f"[成功] 塗鴉批量解碼完成！已將 {output_format} 格式結果儲存至：{output_log}")


# ================= 執行設定區 =================
# 你可以自由選擇你想產出的格式與 LOG 檔名

# decode_hawrin_unified("ref/紅外線遙控器紀錄 - 工作表2.csv", "hawrin_hex.log", "HEX")
# decode_hawrin_unified("ref/紅外線遙控器紀錄 - 工作表2.csv", "hawrin_bit.log", "BIT")

# decode_hawrin_unified("ref/IR 學習紀錄.txt", "hawrin_hex_temp.log", "HEX")
# decode_hawrin_unified("ref/IR 學習紀錄.txt", "hawrin_bit_temp.log", "BIT")

# decode_hawrin_unified("ref/開關紀錄.txt", "hawrin_hex_onoff.log", "HEX")
# decode_hawrin_unified("ref/開關紀錄.txt", "hawrin_bit_onoff.log", "BIT")

# === 塗鴉 Base64 批量解碼執行區 ===
decode_tuya_base64_file("ref/其它紀錄.TXT", "hawrin_hex_other.log", "HEX")
decode_tuya_base64_file("ref/其它紀錄.TXT", "hawrin_bit_other.log", "BIT")
import base64
import struct
import ctypes

class HawrinProtocolStruct(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        # 區塊 A (6 Bytes)
        ("magic_0", ctypes.c_uint8),          # Byte 0: 推定 0x83
        ("magic_1", ctypes.c_uint8),          # Byte 1: 推定 0x06
        
        # Byte 2: 風速與電源控制
        ("fan_speed_base", ctypes.c_uint8, 2),  # bit 0~1 (基礎風速：0:自動, 1:強, 2:弱, 3:微/靜)
        ("power_toggle", ctypes.c_uint8, 1),    # bit 2 (電源 TOGGLE)
        ("unknown_b2_high", ctypes.c_uint8, 5), # bit 3~7 (未知)
        
        # Byte 3: 運作模式與目標溫度設定
        ("operation_mode", ctypes.c_uint8, 4),  # bit 0~3 (運作模式：0:暖氣, 1:全自動, 2:冷氣, 3:除溼, 4:送風)
        ("temp_high", ctypes.c_uint8, 4),     # bit 4~7 (目標溫度 - 16)
        
        ("unknown_b4", ctypes.c_uint8),       # Byte 4: 未知 (❓ 待驗證全自動旗標)
        ("turbo_mode", ctypes.c_uint8),       # Byte 5: 強力運行控制 (開啟為 0x90，關閉為 0x00) (✅ 已驗證)
        
        # 區塊 B (8 Bytes)
        # Byte 6: 低 5 位為小時 (24小時制)，高 3 位固定為 4 (即 0b100)
        ("hour", ctypes.c_uint8, 5),          # bit 0~4 (小時)
        ("unknown_b6", ctypes.c_uint8, 3),    # bit 5~7 (未知，常見為 4)
        
        # Byte 7: 低 6 位為分鐘，高 2 位未知 (常見為 0)
        ("minute", ctypes.c_uint8, 6),        # bit 0~5 (分鐘)
        ("unknown_b7", ctypes.c_uint8, 2),    # bit 6~7 (未知)
        
        ("swing_trigger", ctypes.c_uint8),    # Byte 8: 擺風按鍵單次觸發旗標 (Swing V: 0x40, Swing H: 0x80) (✅ 已驗證)
        ("unknown_bytes_b", ctypes.c_uint8 * 4),  # Byte 9 ~ 12: 未知 (常見全 0)
        ("checksum1", ctypes.c_uint8),        # Byte 13: Checksum 1
        
        # 區塊 C (7 Bytes)
        # Byte 14: 核心功能/狀態控制
        ("unknown_b14_low", ctypes.c_uint8, 2),  # bit 0~1 (未知)
        ("silent_mode", ctypes.c_uint8, 1),      # bit 2 (靜音風速輔助旗標：1:靜音, 0:微風/其他)
        ("unknown_b14_mid", ctypes.c_uint8, 2),  # bit 3~4 (未知)
        ("eco_mode", ctypes.c_uint8, 1),         # bit 5 (節能運行旗標：1:開啟 0x20, 0:關閉) (✅ 已驗證)
        ("unknown_b14_high", ctypes.c_uint8, 2), # bit 6~7 (未知)
        
        ("unknown_b15", ctypes.c_uint8),      # Byte 15: 未知 (❓ 待驗證暫存器/功能代碼)
        ("unknown_b16", ctypes.c_uint8),      # Byte 16: 未知 (常見為 0x00)
        ("unknown_b17", ctypes.c_uint8),      # Byte 17: 未知 (常見為 0x00)
        ("unknown_b18", ctypes.c_uint8),      # Byte 18: 未知 (常見為 0x08)
        ("unknown_b19", ctypes.c_uint8),      # Byte 19: 未知 (常見為 0x00 或 0x80)
        ("checksum2", ctypes.c_uint8),        # Byte 20: Checksum 2
    ]

class HawrinUnion(ctypes.Union):
    _pack_ = 1
    _fields_ = [
        ("fields", HawrinProtocolStruct),
        ("bytes", ctypes.c_uint8 * 21)
    ]

def generate_hawrin_hex(temp=26, power_toggle=0, fan_speed="auto", mode="cool", turbo=False, eco=False, swing=None, hour=22, minute=29, unknown_defaults=None):
    """
    設定遙控器狀態並自動產出帶有雙 Checksum 的 HEX 字串（格式：A | B | C）。
    
    參數:
      temp (int): 目標溫度 (16~30)
      power_toggle (int): 電源切換旗標 (0 或 1)
      fan_speed (str): 風速 ('auto', 'high', 'low', 'micro', 'quiet')
      mode (str): 運作模式 ('heat', 'auto', 'cool', 'dry', 'fan')
      turbo (bool): 是否開啟強力運行 (True/False)
      eco (bool): 是否開啟節能運行 (True/False)
      swing (str): 擺風單次觸發 ('swing_v' 即垂直擺風/韻律風, 'swing_h' 即水平擺風/左右風, 或 None)
      hour (int): 小時 (0~23)
      minute (int): 分鐘 (0~59)
      unknown_defaults (dict): 用於自訂覆寫的未知欄位預設值，例如 {'unknown_b15': 0x01}
    """
    u = HawrinUnion()
    
    # 1. 填入推定與常見的預設常數
    u.fields.magic_0 = 0x83
    u.fields.magic_1 = 0x06
    
    u.fields.fan_speed_base = 0
    u.fields.unknown_b2_high = 0
    
    # 預設模式為冷氣 (2)
    u.fields.operation_mode = 2
    
    u.fields.unknown_b4 = 0
    u.fields.turbo_mode = 0
    
    u.fields.unknown_b6 = 4  # 使高 3 位為 0b100 (4)
    u.fields.unknown_b7 = 0
    
    u.fields.swing_trigger = 0
    for i in range(4):
        u.fields.unknown_bytes_b[i] = 0
        
    u.fields.unknown_b14_low = 0
    u.fields.silent_mode = 0
    u.fields.unknown_b14_mid = 0
    u.fields.eco_mode = 0
    u.fields.unknown_b14_high = 0
    
    u.fields.unknown_b15 = 0x01 # 預設保留為常數 0x01 (未驗證)
    u.fields.unknown_b16 = 0
    u.fields.unknown_b17 = 0
    u.fields.unknown_b18 = 0x08
    u.fields.unknown_b19 = 0
    
    # 2. 填入傳入的已知高階狀態
    u.fields.power_toggle = power_toggle
    
    # 處理運作模式 (已驗證 Byte 3 低 4 位)
    mode = mode.lower() if isinstance(mode, str) else "cool"
    if mode == "heat":
        u.fields.operation_mode = 0
    elif mode == "auto":
        u.fields.operation_mode = 1
    elif mode == "cool":
        u.fields.operation_mode = 2
    elif mode == "dry":
        u.fields.operation_mode = 3
        fan_speed = "auto" # 除溼模式通常強制鎖定自動風速
    elif mode == "fan":
        u.fields.operation_mode = 4
    else:
        raise ValueError("模式必須為 'heat', 'auto', 'cool', 'dry' 或 'fan'")
        
    # 處理風速
    fan_speed = fan_speed.lower() if isinstance(fan_speed, str) else "auto"
    if fan_speed == "auto":
        u.fields.fan_speed_base = 0
        u.fields.silent_mode = 0
    elif fan_speed == "high":
        u.fields.fan_speed_base = 1
        u.fields.silent_mode = 0
    elif fan_speed == "low":
        u.fields.fan_speed_base = 2
        u.fields.silent_mode = 0
    elif fan_speed == "micro":
        u.fields.fan_speed_base = 3
        u.fields.silent_mode = 0
    elif fan_speed == "quiet":
        u.fields.fan_speed_base = 3
        u.fields.silent_mode = 1
    else:
        raise ValueError("風速必須為 'auto', 'high', 'low', 'micro' 或 'quiet'")
        
    # 處理強力運行 (Turbo)
    if turbo:
        u.fields.turbo_mode = 0x90
        u.fields.temp_high = 0  # 協議中的最低溫 (16°C)
        u.fields.fan_speed_base = 1 # 強風
    else:
        if 16 <= temp <= 30:
            u.fields.temp_high = temp - 16
        else:
            raise ValueError("溫度必須介於 16 到 30 度之間")

    # 處理節能運行 (ECO)
    if eco:
        u.fields.eco_mode = 1
        # 如果是微風/靜音風速，ECO下維持微風 (3)
        if u.fields.fan_speed_base == 3:
            u.fields.fan_speed_base = 3
            
    # 處理擺風 (Swing) 單次觸發
    if swing:
        swing = swing.lower()
        if swing == "swing_v" or swing == "vertical":
            u.fields.swing_trigger = 0x40
        elif swing == "swing_h" or swing == "horizontal":
            u.fields.swing_trigger = 0x80
        else:
            raise ValueError("擺風參數必須為 'swing_v', 'swing_h' 或 None")

    if 0 <= hour <= 23:
        u.fields.hour = hour
    else:
        raise ValueError("小時必須介於 0 到 23 之間")
        
    if 0 <= minute <= 59:
        u.fields.minute = minute
    else:
        raise ValueError("分鐘必須介於 0 到 59 之間")
        
    # 3. 填入自訂的未知與覆寫欄位
    if unknown_defaults:
        for k, v in unknown_defaults.items():
            # 相容性映射：將舊的未知欄位名稱映射到新的欄位名稱
            mapped_k = k
            if k == "unknown_b2_low":
                mapped_k = "fan_speed_base"
            elif k == "unknown_b14" or k == "silent_fan_flag":
                # 直接寫入 Byte 14 實體數值
                u.bytes[14] = v
                continue
            elif k == "temp_low":
                mapped_k = "operation_mode"
            elif k == "unknown_b5":
                mapped_k = "turbo_mode"
                
            if hasattr(u.fields, mapped_k):
                setattr(u.fields, mapped_k, v)
                
    # 4. 計算與填入雙 Checksum
    # Checksum 1: Byte 0 ~ 12 進行 XOR，最後再 XOR 0x85
    c1 = 0
    for i in range(13):
        c1 ^= u.bytes[i]
    c1 ^= 0x85
    u.fields.checksum1 = c1
    
    # Checksum 2: Byte 14 ~ 19 進行加總，取 Modulo 256
    c2 = 0
    for i in range(14, 20):
        c2 += u.bytes[i]
    c2 &= 0xFF
    u.fields.checksum2 = c2
    
    # 5. 還原回帶有 | 的 HEX 格式
    fixed_block_a = " ".join(f"{u.bytes[x]:02X}" for x in range(0, 6))
    fixed_block_b = " ".join(f"{u.bytes[x]:02X}" for x in range(6, 14))
    fixed_block_c = " ".join(f"{u.bytes[x]:02X}" for x in range(14, 21))
    
    return f"{fixed_block_a} | {fixed_block_b} | {fixed_block_c}"

def fix_hawrin_checksums(hex_string_with_pipes):
    """
    輸入帶有 | 的 3 區塊 HEX 字串，自動計算並糾正兩組 Checksum，吐出正確的 HEX 字串。
    """
    # 根據 | 切割出三個獨立區塊的字串
    blocks = hex_string_with_pipes.split('|')
    if len(blocks) < 3:
        print("[錯誤] 輸入格式不正確，必須包含兩個 '|' 以區分三個區塊")
        return hex_string_with_pipes

    # 將所有區塊的 Hex 轉成整數陣列，並記錄每個區塊的 Byte 長度
    block_a_bytes = [int(x, 16) for x in blocks[0].split()]
    block_b_bytes = [int(x, 16) for x in blocks[1].split()]
    block_c_bytes = [int(x, 16) for x in blocks[2].split()]
    
    # 合併成一個完整的 21 Bytes 陣列進行計算 (忽略截斷或多餘的長度，只取標準 21 Bytes 結構)
    full_bytes = block_a_bytes + block_b_bytes + block_c_bytes
    if len(full_bytes) < 21:
        print(f"[錯誤] 資料總長度不足 21 Bytes (目前僅 {len(full_bytes)} Bytes)，無法計算 Checksum")
        return hex_string_with_pipes

    # 1. 修正 Checksum 1 (位於第 14 個 Byte，即索引 13)
    # 公式：Byte 0 ~ Byte 12 進行 XOR，最後再 XOR 0x85
    calc_c1 = 0
    for b in full_bytes[:13]:
        calc_c1 ^= b
    calc_c1 ^= 0x85
    full_bytes[13] = calc_c1

    # 2. 修正 Checksum 2 (位於第 21 個 Byte，即索引 20)
    # 公式：Byte 14 ~ Byte 19 進行加總，取 Modulo 256
    calc_c2 = sum(full_bytes[14:20]) & 0xFF
    full_bytes[20] = calc_c2

    # 3. 重新還原回帶有 | 的格式
    fixed_block_a = " ".join(f"{x:02X}" for x in full_bytes[0:6])
    fixed_block_b = " ".join(f"{x:02X}" for x in full_bytes[6:14])
    fixed_block_c = " ".join(f"{x:02X}" for x in full_bytes[14:21])
    
    fixed_hex_string = f"{fixed_block_a} | {fixed_block_b} | {fixed_block_c}"
    return fixed_hex_string

def hex_to_raw_with_gaps(hex_string_with_pipes):
    # 根據 | 切割出三個獨立的區塊
    blocks = hex_string_with_pipes.split("|")

    # 定義華菱 (HAWRIN / Tuya) 底層物理時脈基準 (微秒)
    HEADER_MARK = 8370
    HEADER_SPACE = 4500
    BIT_MARK = 600
    ZERO_SPACE = 600
    ONE_SPACE = 1730
    GAP_SPACE = 8370  # 消失的區塊分隔空檔
    END_SPACE = 600  # 補齊偶數的最後長靜音

    raw_timings = []

    # 1. 寫入前導碼 (Preamble) -> 貢獻 2 個數值
    raw_timings.extend([HEADER_MARK, HEADER_SPACE])

    # 2. 逐一轉換區塊
    for i, block in enumerate(blocks):
        clean_hex = block.replace(" ", "").strip()
        if not clean_hex:
            continue

        bytes_list = [
            int(clean_hex[j : j + 2], 16) for j in range(0, len(clean_hex), 2)
        ]

        # LSB 第一，將 Hex 轉為實體波形
        for byte_val in bytes_list:
            for bit_idx in range(8):
                bit = (byte_val >> bit_idx) & 1
                raw_timings.extend([BIT_MARK, ONE_SPACE if bit == 1 else ZERO_SPACE])

        # 3. 核心修正：如果後面還有區塊，必須把實體分隔空檔補回去 -> 貢獻 2 個數值
        if i < len(blocks) - 1:
            raw_timings.extend([BIT_MARK, GAP_SPACE])

    # 4. 寫入結束標記 (Stop Mark) -> 貢獻 1 個數值
    raw_timings.append(BIT_MARK)
    print(f"實體波形長度: {len(raw_timings)} (應為 343 奇數)")

    # 5. 自動補齊最後一個長靜音，滿足 Tuya 編碼器對偶數的需求
    if len(raw_timings) % 2 != 0:
        raw_timings.append(END_SPACE)
        print(f"已補齊結尾靜音，最終輸出長度: {len(raw_timings)} (完美偶數)")

    raw_str = ", ".join(str(t) for t in raw_timings)
    print("-" * 50)
    print(raw_str)
    print("-" * 50)

    return raw_timings




def raw_timings_to_tuya_base64(raw_timings):
    """
    將實體波形微秒陣列 (Raw Timings) 轉譯並壓縮為 Tuya 專用 Base64 字串。

    參數:
      raw_timings: List[int]，例如 [8370, 4500, 570, 1730, ...]
    返回:
      str: Base64 編碼字串
    """
    # 1. 確保防呆：Tuya 編碼器要求長度必須為偶數（成對的 Mark/Space）
    # 如果傳入奇數長度，自動補上最後的長靜音 (10000μs)
    working_timings = list(raw_timings)
    if len(working_timings) % 2 != 0:
        working_timings.append(10000)

    # 2. 將微秒整數陣列打包成 16-bit 小端序 (Little-Endian) 的二進位流
    byte_stream = bytearray()
    for val in working_timings:
        byte_stream.extend(struct.pack("<H", val))

    # 3. 執行 Tuya 特規 LZ77 串流壓縮演算法
    compressed = bytearray()
    i = 0
    literals = bytearray()

    def flush_literals():
        nonlocal literals, compressed
        while len(literals) > 0:
            chunk = literals[:32]
            literals = literals[32:]
            header = 0 | (len(chunk) - 1)
            compressed.append(header)
            compressed.extend(chunk)

    while i < len(byte_stream):
        match_len = 0
        match_dist = 0
        window_start = max(0, i - 8192)  # 8kB 滑動視窗

        for j in range(window_start, i):
            k = 0
            while (
                i + k < len(byte_stream)
                and byte_stream[j + (k % (i - j))] == byte_stream[i + k]
                and k < 264
            ):
                k += 1
            if k > match_len:
                match_len = k
                match_dist = i - j

        if match_len >= 3:
            flush_literals()
            d_val = match_dist - 1
            d_high = (d_val >> 8) & 0b11111
            d_low = d_val & 0xFF

            if match_len <= 8:
                l_code = match_len - 2
                header = (l_code << 5) | d_high
                compressed.extend([header, d_low])
            else:
                l_code = 7
                header = (l_code << 5) | d_high
                compressed.extend([header, match_len - 9, d_low])
            i += match_len
        else:
            literals.append(byte_stream[i])
            i += 1
            if len(literals) == 32:
                flush_literals()

    flush_literals()

    # 4. 最終 Base64 封裝
    return base64.b64encode(compressed).decode()


# ================= 執行區 =================
if __name__ == "__main__":
    print("開始驗證 Union 結構與 generate_hawrin_hex 產出邏輯...\n")
    
    # 測試案例 1：hawrin_hex.log 第一筆真實數據
    # 真實數據：[01] 83 06 07 A2 00 00 | 96 1D 00 00 00 00 00 2E | 04 01 00 00 08 00 0D
    expected_hex_1 = "83 06 07 A2 00 00 | 96 1D 00 00 00 00 00 2E | 04 01 00 00 08 00 0D"
    generated_hex_1 = generate_hawrin_hex(
        temp=26,
        power_toggle=1,
        hour=22,           # 22 點 (0x16) + 0x80 (高3位為4) -> 0x96
        minute=29,         # 29 分 (0x1D) -> 0x1D
        unknown_defaults={
            "unknown_b2_low": 3,
            "unknown_b14": 4,
            "unknown_b15": 1
        }
    )
    
    # 測試案例 2：hawrin_hex_temp.log 第三筆真實數據
    # 真實數據：[11] 83 06 00 B2 00 00 | 89 17 00 00 00 00 00 2C | 00 02 00 00 08 00 0A
    expected_hex_2 = "83 06 00 B2 00 00 | 89 17 00 00 00 00 00 2C | 00 02 00 00 08 00 0A"
    generated_hex_2 = generate_hawrin_hex(
        temp=27,
        power_toggle=0,
        hour=9,            # 9 點 (0x09) + 0x80 (高3位為4) -> 0x89
        minute=23,         # 23 分 (0x17) -> 0x17
        unknown_defaults={
            "unknown_b15": 2
        }
    )

    print("測試案例 1:")
    print("  預期 HEX:", expected_hex_1)
    print("  產出 HEX:", generated_hex_1)
    if generated_hex_1 == expected_hex_1:
        print("  結果: [PASS] 100% 相同，雙 Checksum 計算完美吻合！")
    else:
        print("  結果: [FAIL] 不吻合")
        
    print("\n測試案例 2:")
    print("  預期 HEX:", expected_hex_2)
    print("  產出 HEX:", generated_hex_2)
    if generated_hex_2 == expected_hex_2:
        print("  結果: [PASS] 100% 相同，雙 Checksum 計算完美吻合！")
    else:
        print("  結果: [FAIL] 不吻合")
    
    print("\n" + "=" * 60)
    print("驗證新增的高階風速設定參數:")
    for speed in ["auto", "high", "low", "micro", "quiet"]:
        hex_out = generate_hawrin_hex(
            temp=26,
            power_toggle=0,
            fan_speed=speed,
            hour=22,
            minute=37
        )
        print(f"  風速 {speed:6s} 產出 HEX: {hex_out}")

    print("\n" + "=" * 60)
    print("將產出 HEX 轉換為塗鴉代碼測試:")
    tuya_base64_code = raw_timings_to_tuya_base64(hex_to_raw_with_gaps(generated_hex_1))
    print("塗鴉代碼:", tuya_base64_code)

    # 請貼上帶有 | 分隔的正確 Hex 紀錄
    input_hex = "83 06 04 00 00 00 | 88 0B 00 00 00 00 00 26 | 00 01 00 00 08 00 09"
    correct_hex = fix_hawrin_checksums(input_hex)
    print("修正後 HEX:", correct_hex)
    raw_timings = hex_to_raw_with_gaps(correct_hex)
    tuya_base64_code = raw_timings_to_tuya_base64(raw_timings)

    print("產出的驅動代碼：")
    print(tuya_base64_code)
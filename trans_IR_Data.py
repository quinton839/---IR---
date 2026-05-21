import csv
import os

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


# ================= 執行設定區 =================
# 你可以自由選擇你想產出的格式與 LOG 檔名

decode_hawrin_unified("ref/紅外線遙控器紀錄 - 工作表2.csv", "hawrin_hex.log", "HEX")
decode_hawrin_unified("ref/紅外線遙控器紀錄 - 工作表2.csv", "hawrin_bit.log", "BIT")
# ================= 執行設定區 =================
# 你可以自由選擇你想產出的格式與 LOG 檔名

decode_hawrin_unified("ref/IR 學習紀錄.txt", "hawrin_hex_temp.log", "HEX")
decode_hawrin_unified("ref/IR 學習紀錄.txt", "hawrin_bit_temp.log", "BIT")

decode_hawrin_unified("ref/開關紀錄.txt", "hawrin_hex_onoff.log", "HEX")
decode_hawrin_unified("ref/開關紀錄.txt", "hawrin_bit_onoff.log", "BIT")
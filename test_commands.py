import retrans_IR
import os

def generate_base64(f, test_name, description, expected, **kwargs):
    hex_str = retrans_IR.generate_hawrin_hex(**kwargs)
    raw_timings = retrans_IR.hex_to_raw_with_gaps(hex_str)
    base64_code = retrans_IR.raw_timings_to_tuya_base64(raw_timings)
    
    f.write(f"### {test_name}\n\n")
    f.write(f"**目的**: {description}  \n")
    f.write(f"**預期行為**: {expected}\n\n")
    f.write(f"**發送參數**: `{kwargs}`\n")
    f.write(f"**產出 HEX**: `{hex_str}`\n\n")
    f.write("```yaml\n")
    f.write(f"tuya_base64: {base64_code}\n")
    f.write("```\n\n")
    f.write("- [ ] 測試成功\n")
    f.write("- [ ] 測試失敗\n")
    f.write("- **觀察結果**: \n")
    f.write("---\n\n")

if __name__ == "__main__":
    output_path = r"e:\NewHome\HA\冷氣 IR 紀錄\今日測試項目清單.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# 冷氣 IR 測試清單 (今日推導驗證)\n\n")
        f.write("請依序發送以下 Tuya Base64 代碼，並觀察實體冷氣的反應，最後將結果記錄下來。\n\n")

        # 測試 1: 顯示開關驗證 (Byte 6 bit 5)
        generate_base64(
            f, "測試 1: 顯示開關 (Display Toggle)",
            "測試 Byte 6 bit 5 (0x20) 是否為實體顯示燈的開關。",
            "冷氣面板的顯示燈應切換狀態 (亮->暗 或 暗->亮)，並伴隨短嗶聲。",
            temp=26, power_toggle=0, mode="cool",
            unknown_defaults={"unknown_b6": 5, "unknown_b15": 0}
        )

        # 測試 2: 電源按鍵分類碼驗證 (Byte 15 = 0x01)
        generate_base64(
            f, "測試 2: 電源開關功能碼 (Byte 15 = 0x01)",
            "改變溫度到 25 度，但沒有啟用電源 toggle 旗標，卻將 Byte 15 設為 0x01 (電源)。",
            "觀察冷氣是單純調溫到 25 度，還是會因為 Byte 15 的 0x01 而直接關機/開機。",
            temp=25, power_toggle=0, mode="cool",
            unknown_defaults={"unknown_b15": 1}
        )

        # 測試 3: 溫度按鍵分類碼驗證 (Byte 15 = 0x02)
        generate_base64(
            f, "測試 3: 溫度功能碼與電源 Toggle 衝突 (Byte 15 = 0x02)",
            "發送實體的電源 Toggle 開關機，但把功能碼設為 0x02 (溫度)。",
            "觀察冷氣是否依然能正常開關機，或者是冷氣會因此忽略該指令（無反應）。",
            temp=26, power_toggle=1, mode="cool",
            unknown_defaults={"unknown_b15": 2}
        )

        # 測試 4: 全自動模式基礎測試
        generate_base64(
            f, "測試 4: 全自動模式 (Auto Mode) 基礎測試",
            "使用 Auto 模式 (模式代碼 1)，不強制設定 Byte 4 為 0x80。",
            "冷氣應順利切換到全自動模式。",
            temp=25, power_toggle=0, mode="auto",
            unknown_defaults={"unknown_b15": 0x17}
        )

        # 測試 5: 全自動模式附加 Byte 4 = 0x80
        generate_base64(
            f, "測試 5: 全自動模式 (Auto Mode) + Byte 4 (0x80)",
            "使用 Auto 模式，並手動將 Byte 4 設為 0x80。",
            "觀察冷氣是否有發出嗶聲並接受，與測試 4 在機器上是否有任何明顯差異。",
            temp=25, power_toggle=0, mode="auto",
            unknown_defaults={"unknown_b4": 0x80, "unknown_b15": 0x17}
        )

        # 測試 6: 左右擺風 (Swing H) 測試
        generate_base64(
            f, "測試 6: 左右擺風單次觸發 (Swing H)",
            "發送一次左右擺風指令。",
            "因為是 Toggle 機制，原本關閉的左右擺風會打開，反之亦然。",
            temp=26, power_toggle=0, mode="cool", swing="swing_h",
            unknown_defaults={"unknown_b15": 8}
        )

        # 測試 7: 節能運行 (ECO) 測試
        generate_base64(
            f, "測試 7: 節能模式開啟 (ECO)",
            "測試開啟節能運行 (Byte 14 bit 5 = 1)。",
            "冷氣應進入節能模式 (可能風速降低、面板有 ECO 燈號)。",
            temp=26, power_toggle=0, mode="cool", eco=True,
            unknown_defaults={"unknown_b15": 0x0C}
        )

    print(f"測試清單已產生至: {output_path}")

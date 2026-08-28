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
    output_path = r"e:\NewHome\HA\冷氣 IR 紀錄\情境測試清單.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# 🥶 日常情境切換測試\n\n")
        f.write("冷氣遙控器的特性是「每次按下按鍵都會發送完整的狀態」。這些測試將驗證在多種功能同時組合與切換時，冷氣是否能正確解析完整的狀態，不會因為功能衝突而當機或重置。\n\n")

        f.write("## 情境 A：夏日下班回家 (快速降溫 -> 恆溫)\n\n")
        
        generate_base64(
            f, "A-1. 按下電源開機 (設定強力運轉)",
            "剛到家，需要快速降溫。開啟冷氣、24度、強風、開啟強力模式(Turbo)。",
            "冷氣開機，進入強力運轉模式。",
            temp=24, power_toggle=1, mode="cool", fan_speed="high", turbo=True,
            unknown_defaults={"unknown_b15": 0x01} # 模擬按下電源鍵
        )

        generate_base64(
            f, "A-2. 按下溫度調整 (切換舒適恆溫)",
            "覺得涼了。直接按溫度調高到 26度，這會讓冷氣維持運作，但因為我們傳送的封包中去掉了 Turbo 旗標且風速改為自動，所以 Turbo 會解除。",
            "嗶聲後，強力運轉關閉，風速變為自動，冷氣維持運轉且溫度設定為 26 度。",
            temp=26, power_toggle=0, mode="cool", fan_speed="auto", turbo=False,
            unknown_defaults={"unknown_b15": 0x02} # 模擬按下溫度鍵
        )


        f.write("## 情境 B：夜間舒眠 (低干擾模式)\n\n")

        generate_base64(
            f, "B-1. 按下 ECO 鍵",
            "從剛剛的狀態，開啟節能模式 (ECO)、風速切換至靜音(Quiet)。",
            "風速降到最低(靜音)，進入節能狀態。",
            temp=26, power_toggle=0, mode="cool", fan_speed="quiet", eco=True,
            unknown_defaults={"unknown_b15": 0x0C} # 模擬按下 ECO 鍵
        )

        generate_base64(
            f, "B-2. 半夜微調溫度",
            "半夜覺得有點冷，盲按遙控器將溫度提高到 27 度，其他狀態不能變動。",
            "嗶聲後設定為 27 度。風速必須維持靜音，且仍在 ECO 模式下 (面板可能顯示 ECO)。",
            temp=27, power_toggle=0, mode="cool", fan_speed="quiet", eco=True,
            unknown_defaults={"unknown_b15": 0x02} # 模擬按下溫度鍵
        )


        f.write("## 情境 C：梅雨季除溼 (特殊模式限制)\n\n")

        generate_base64(
            f, "C-1. 切換至除溼模式",
            "不關機直接切換到除溼模式，溫度 25 度。",
            "冷氣進入除溼模式，風速通常會被機體強制鎖定（不管發送什麼風速）。",
            temp=25, power_toggle=0, mode="dry", fan_speed="auto", eco=False,
            unknown_defaults={"unknown_b15": 0x06} # 模擬按下模式鍵
        )

        generate_base64(
            f, "C-2. 直接關機",
            "覺得乾爽了，直接關機。",
            "冷氣停止運作，擺葉收起。",
            temp=25, power_toggle=1, mode="dry", fan_speed="auto",
            unknown_defaults={"unknown_b15": 0x01} # 模擬按下電源鍵
        )

    print(f"情境測試清單已產生至: {output_path}")

# hawrin-ac-ir-encoder

[繁體中文](#繁體中文) | [English](#english)

---

## 繁體中文

華菱冷氣（HAWRIN / 塗鴉生態系）紅外線協議逆向分析與編碼產生器。

### 專案簡介 (Introduction)

本專案旨在透過物理訊號錄製與黑箱測試，逆向工程分析**華菱冷氣 (HAWRIN)** 的紅外線遙控器通訊協議。華菱冷氣採用塗鴉 (Tuya) 特規的 3 區塊（共 21 位元組 / 168 Bits）長碼協定。

本專案實作了精準的類 C++ `Union` / `Bit-fields` 位元結構對齊，並提供高階 Python 函數：您只需輸入溫度、電源切換、小時與分鐘等控制狀態，即可自動生成包含**雙 Checksum 修正**的 HEX 封包，並將其還原為物理微秒脈衝 (Raw Timings)，最後透過塗鴉特規的 **LZ77 壓縮演算法** 輸出為 Base64 驅動代碼。這能極大方便智慧家庭玩家（如 Home Assistant、ESPHome、Broadlink 等）直接控制華菱冷氣。

### 檔案結構說明 (File Structure)

```
ac-ir/
├── retrans_IR.py              核心編碼器
├── trans_IR_Data.py           RAW → HEX/BIT 解碼
├── scenario_tests.py          情境測試
├── test_*.py                  單元測試
├── ref/
│   ├── 華菱冷氣/              原始 IR 學習紀錄與實驗筆記
│   └── HERAN風扇/             風扇遙控器紀錄
├── logs/                      分析日誌（hawrin_*.log、test_results.txt）
├── docs/reverse-engineering/  逆向工程流程、假設、測試清單
└── Node-RED/                  HA state → IR Base64 轉換
```

逆向工程完整流程見 [`docs/reverse-engineering/WORKFLOW.md`](docs/reverse-engineering/WORKFLOW.md)。

* `retrans_IR.py`：核心模組。包含 `HawrinUnion` 協定結構、`generate_hawrin_hex` 狀態生成函數、`hex_to_raw_with_gaps` 脈衝還原函數，以及 `raw_timings_to_tuya_base64` 壓縮轉譯器。
* `trans_IR_Data.py`：解碼輔助工具。可讀取錄製的 RAW 時脈 CSV 檔，根據長靜音門檻自動切換、對齊並並排輸出 HEX / BIT 二進位日誌檔（輸出至 `logs/`）。

---

### 快速開始 / 使用範例 (Quick Start / Usage)

您可以在 Python 中直接載入並生成紅外線代碼。例如，生成一組「**設定溫度 26 度、開機 TOGGLE、在晚上 10 點 29 分發送**」的訊號：

```python
from retrans_IR import generate_hawrin_hex, hex_to_raw_with_gaps, raw_timings_to_tuya_base64

# 1. 根據遙控器狀態產出帶有校驗的 HEX 封包
hex_string = generate_hawrin_hex(
    temp=26,             # 溫度: 26 (Byte 3 會自動計算 temp - 16 = 10)
    power_toggle=1,      # 電源切換: 1 (對應 Byte 2 的 bit 2)
    hour=22,             # 小時: 22點 (24小時制，對應 Byte 6 的低 5 位)
    minute=29,           # 分鐘: 29分 (對應 Byte 7 的低 6 位)
    unknown_defaults={
        "unknown_b2_low": 3,
        "unknown_b14": 4,
        "unknown_b15": 1
    }
)

print(f"生成的 HEX 協議封包:\n{hex_string}")
# 輸出: 83 06 07 A2 00 00 | 96 1D 00 00 00 00 00 2E | 04 01 00 00 08 00 0D

# 2. 還原為實體紅外線微秒時脈 (Raw Timings)
raw_timings = hex_to_raw_with_gaps(hex_string)

# 3. 轉譯並壓縮為塗鴉 (Tuya) 特規的 Base64 代碼
tuya_base64 = raw_timings_to_tuya_base64(raw_timings)
print(f"\n塗鴉 Base64 驅動代碼:\n{tuya_base64}")
# 輸出可用於 Home Assistant 或塗鴉 Smart Life 智慧家庭發送
```

---

### 法律免責聲明 (Legal Disclaimer)

> [!WARNING]
> 本專案純屬**個人學術研究與智慧家庭 DIY 興趣實作**，與「華菱冷氣 (HAWRIN)」或「塗鴉智能 (Tuya Smart)」官方無任何關聯。
> 
> 本專案中的所有協議資訊均是透過物理紅外線訊號的「黑箱分析與逆向推導」獲得，無涉及任何智慧財產權侵害。作者不保證軟體程式碼的完全適用性與安全性。使用者因使用本專案程式碼直接或間接造成冷氣設備、硬體、萬用遙控器損壞或人身財產損失，作者一概不負任何法律與損害賠償責任。請在完全知情且自行承擔風險的前提下進行使用。

### 開源授權 (License)

本專案採用 **[MIT License](LICENSE)** 開源授權。

---

## English

Reverse Engineering and Code Generator for Hawrin AC (HAWRIN / Tuya Ecosystem) Infrared Protocol.

### Introduction

This project aims to reverse-engineer the infrared remote control communication protocol of **Hawrin Air Conditioners (HAWRIN)** through black-box physical signal recording and testing. Hawrin AC units utilize a Tuya-specific 3-block long-frame protocol (totaling 21 bytes / 168 Bits).

This project implements a precise equivalent of C++ `Union` / `Bit-fields` structure alignment in Python. It provides high-level APIs that allow you to generate valid HEX packets with **automatically corrected dual checksums** by simply specifying AC control states (e.g., target temperature, power toggle, hour, and minute). It also reconstructs physical raw microsecond timings and compresses them into Tuya-compliant **Base64 codes via the special LZ77 algorithm**, making it extremely easy for smart home enthusiasts (such as Home Assistant, ESPHome, and Broadlink users) to control their AC units.

### File Structure

* `retrans_IR.py`: Core module. Contains the `HawrinUnion` protocol structure, the `generate_hawrin_hex` generator, the `hex_to_raw_with_gaps` timings reconstructor, and the `raw_timings_to_tuya_base64` Tuya compressor.
* `trans_IR_Data.py`: Utility tool to batch-decode raw timing CSV files and export them as aligned HEX/BIT binary logs (e.g., `hawrin_hex.log`).

---

### Quick Start / Usage

You can directly import and generate infrared codes in Python. For instance, generating a signal for "**target temp 26°C, power TOGGLE, sent at 22:29 (10:29 PM)**":

```python
from retrans_IR import generate_hawrin_hex, hex_to_raw_with_gaps, raw_timings_to_tuya_base64

# 1. Generate the HEX protocol packet with corrected checksums
hex_string = generate_hawrin_hex(
    temp=26,             # Temperature: 26 (Byte 3 auto-calculates temp - 16 = 10)
    power_toggle=1,      # Power toggle: 1 (mapped to Byte 2, bit 2)
    hour=22,             # Hour: 22 (24-hour format, mapped to Byte 6, low 5 bits)
    minute=29,           # Minute: 29 (mapped to Byte 7, low 6 bits)
    unknown_defaults={
        "unknown_b2_low": 3,
        "unknown_b14": 4,
        "unknown_b15": 1
    }
)

print(f"Generated HEX Protocol Packet:\n{hex_string}")
# Output: 83 06 07 A2 00 00 | 96 1D 00 00 00 00 00 2E | 04 01 00 00 08 00 0D

# 2. Reconstruct physical infrared raw pulse timings (microsecond array)
raw_timings = hex_to_raw_with_gaps(hex_string)

# 3. Transpile and compress to Tuya-specific Base64 code
tuya_base64 = raw_timings_to_tuya_base64(raw_timings)
print(f"\nTuya Base64 Code:\n{tuya_base64}")
# Output ready to be sent using Home Assistant or Tuya Smart Life integration
```

---

### Legal Disclaimer

> [!WARNING]
> This project is strictly for **personal academic research and smart home DIY hobbyist purposes**. It is not affiliated, associated, or officially connected with "HAWRIN Air Conditioners" or "Tuya Smart".
> 
> All protocol specifications within this project were derived via "black-box analysis and reverse-engineering of physical infrared waveforms" without infringing any intellectual property rights. The author makes no warranties about the completeness or safety of this code. The author shall not be held liable for any hardware damage (including but not limited to AC units, universal remotes), personal injury, or financial loss caused directly or indirectly by using this software. Use entirely at your own risk.

### License

This project is licensed under the **[MIT License](LICENSE)**.

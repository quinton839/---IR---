# 華菱冷氣 IR 逆向工程流程

本文件記錄 Hawrin/Tuya 168-bit 長碼 IR 協定的逆向工程方法與產出物對照。

## 目標

從實體紅外線脈衝出發，推導出可程式化產生任意控制指令（溫度、開關、風速等）的編碼器，並整合至 Home Assistant（透過 Node-RED + MQTT dummy entity）。

## 流程概覽

```
實體遙控器 ──IR──▶ 萬用學習器錄製 RAW
                        │
                        ▼
              trans_IR_Data.py 解碼
                        │
                        ▼
              hawrin_hex.log / hawrin_bit.log（logs/）
                        │
                        ▼
              人工比對、假設驗證（docs/reverse-engineering/）
                        │
                        ▼
              retrans_IR.py 位元結構 + Checksum
                        │
                        ▼
              Tuya LZ77 → Base64（Node-RED/tuya_lz77_compress.js）
                        │
                        ▼
              Broadlink / ESP 發送
```

## 目錄對照

| 路徑 | 內容 |
|------|------|
| [`ref/華菱冷氣/`](../ref/華菱冷氣/) | 原始 IR 學習紀錄、CSV、開關/溫度實驗筆記 |
| [`ref/HERAN風扇/`](../ref/HERAN風扇/) | HERAN 風扇遙控器紀錄（延伸實驗） |
| [`logs/`](../logs/) | `trans_IR_Data.py` 產出的 HEX/BIT 分析日誌 |
| [`docs/reverse-engineering/`](./) | 假設、測試清單、本流程文件 |
| [`Node-RED/`](../Node-RED/) | HA climate state → IR Base64 轉換腳本 |
| `retrans_IR.py` | 核心編碼器（Union 位元對齊 + 雙 Checksum） |
| `trans_IR_Data.py` | RAW CSV → HEX/BIT 批次解碼 |
| `scenario_tests.py` / `test_*.py` | 自動化驗證 |

## 協定要點（已確認）

- **3 區塊 × 7 bytes = 21 bytes（168 bits）** 長碼
- Byte 2 bit 2 = 電源 toggle
- Byte 3 = 溫度 − 16
- Byte 6/7 = 時/分（24h）
- 雙 Checksum：區塊內與跨區塊校驗
- 輸出需經 Tuya LZ77 壓縮後轉 Base64

## 與 HA 正式設定的關係

HA entity 定義（3 台冷氣 + sync_lock）在：

```
ha-config/ha config/packages/mqtt_climates.yaml
```

本 repo **不含** mqtt YAML 實驗稿（已刪除 `HA_YAML/` 副本）。IR 編碼邏輯透過 Node-RED 橋接 dummy MQTT topic。

## 延伸閱讀

- [`分析假設.md`](分析假設.md) — 各 byte/bit 的假設與驗證狀態
- [`情境測試清單.md`](情境測試清單.md) — 系統化測試案例
- [`今日測試項目清單.md`](今日測試項目清單.md) — 單次實驗記錄

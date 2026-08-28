# 華菱冷氣 IR 控制 × HA Climate 整合計畫

> 基於 [分析假設.md](E:\NewHome\HA\冷氣 IR 紀錄\ref\分析假設.md) 的 21-Byte Tuya 長碼協議實測結果，並納入 Versatile Thermostat (VTherm) 的整合設計。

---

## 一、整體架構（納入 Versatile Thermostat）

當引入 `Versatile Thermostat` (VTherm) 的 `over_climate` 模式後，整個控制鏈會變成三層架構：

```text
 1. 智能控制層：Versatile Thermostat (VTherm)
    │  - 讀取房間中心「實體溫度計」
    │  - 執行 Auto-Regulation（自我調節演算法）
    │  - 計算出「補償後」的目標溫度，並下達指令
    ↓
 2. 虛擬狀態層：HA MQTT Climate (我們的目標實例)
    │  - 作為完美的「狀態機」
    │  - 忠實記錄 VTherm 給予的所有屬性 (mode/temp/fan/swing)
    │  - (使用 optimistic: true)
    ↓
 3. 物理轉譯層：Node-RED
    │  - 透過 trigger: state 節點監聽 MQTT Climate 的狀態與屬性變更
    │  - 解析屬性，過濾重複命令（防嗶叫）
    │  - 組裝 21-Byte Tuya 協議
    │  - 轉換為 Base64 透過 Zigbee2MQTT 發射
    ↓
    冷氣執行 (嗶！)
```

---

## 二、VTherm (over_climate) 的影響與應對策略

### 1. 風速陣列的致命「順序」假設（⚠️ 重大警告）
- **行為**：VTherm 的 Auto-Fan 演算法強烈假設底層提供的 `fan_modes` 是**「從最小風排到最大風」**。如果順序亂排，VTherm 會將最前面的風速當成小風，最後面的當成 Turbo，導致自動控溫時給出完全相反的風速。
- **我們的應對**：在底層 MQTT Climate 中，`fan_modes` 陣列**必須嚴格依照 `["auto", "off", "low", "medium", "high"]` 的順序排列**。

### 2. VTherm「不傳遞」Preset 的問題
- **行為**：在 VTherm 介面中切換 Boost (強力) 或 ECO (節能) 時，VTherm 只會自己換算出一個目標溫度（如 16°C）傳給底層，**底層 Climate 永遠收不到 `preset_mode` 的改變**。
- **我們的應對**：若要觸發實體冷氣的 Turbo (0x90)，需要在 Node-RED 中實作「智慧轉譯」：當收到目標溫度為 `16°C` 且風速為 `high` 時，自動在 IR 封包中加上 Turbo 屬性；若溫度高於 28°C 自動加上 ECO 屬性（或保留 HA 底層卡片手動開啟）。

### 3. 溫度被「竄改」的補償現象（Self-Regulation）
- **行為**：房間實際 28°C 時，若設定 26°C，VTherm 可能會發出 `23°C` 給底層。
- **我們的應對**：底層照單全收，Node-RED 據實發送 `23°C` 的 IR 碼即可，這就是 VTherm 的核心價值。

### 4. 頻繁發送導致的「BB 叫」問題（防干擾機制）
- **我們的應對**：Node-RED 必須實作**防重複過濾器**，僅當 `mode`, `temp`, `fan`, `swing`, `preset` 中有任一發生**實質物理改變**時才發射 IR 碼。

---

## 三、IR 協議欄位 → HA Climate 功能對應

### 3-1. HVAC 模式（operation_mode, Byte 3 低 4 位）

| HA `hvac_mode` | IR `operation_mode` | 備註 |
|----------------|------------------------|------|
| `"off"` | — | 發關機封包（`power_toggle=1`），模式保持不變 |
| `"cool"` | `0x2` | |
| `"heat"` | `0x0` | |
| `"dry"` | `0x3` | 風速協議端強制自動，Node-RED 需鎖定 |
| `"fan_only"` | `0x4` | |
| `"auto"` | `0x1` | 需設 Byte 4=`0x80`，Byte 15=`0x17` |

### 3-2. 目標溫度（temp_high, Byte 3 高 4 位）

- **公式**：`目標溫度(°C) - 16`
- **Turbo 限制**：若 `turbo_mode = 0x90`（Turbo 開啟），此欄位強制為 `0x0`（16°C）。

### 3-3. 風速（fan_speed_base + silent_mode 跨區塊聯合控制）

| HA `fan_mode` | `fan_speed_base` (Byte 2) | `silent_mode` (Byte 14) |
|---------------|---------------------------|-------------------------|
| `"auto"` | `0` (0b00) | `0` |
| `"off"` | `3` (0b11) | `1` |
| `"low"` | `2` (0b10) | `0` |
| `"medium"` | `3` (0b11) | `0` (IR端為微風) |
| `"high"` | `1` (0b01) | `0` |

### 3-4. 擺風（swing_trigger, Byte 8 — Toggle 機制）

> 擺風在 IR 協議中是「觸發脈衝」，但 HA 中是「狀態」。
- Node-RED 必須比對「新擺風狀態」與「舊擺風狀態」。
- 僅在狀態**發生改變**的那次封包中，將 Byte 8 的 bit 6 (垂直) 或 bit 7 (水平) 設為 1，其餘時間皆為 0。
- **持久化限制**：必須將目前的擺風真實狀態存入 Node-RED 的持久化 Context 或 HA Input Boolean 中，否則重啟後會錯亂。

### 3-5. Preset 預設模式（對應 Turbo + ECO）

| HA `preset_mode` | IR 行為 | Node-RED 轉譯邏輯 (因應 VTherm 特性) |
|-----------------|---------|------|
| `"none"` | 普通模式 | `Byte 5 = 0x00`, `Byte 14 bit5 = 0` |
| `"boost"` | Turbo 強力 | 若 `temp == 16` 且 `fan == high`，視同 Turbo (`Byte 5 = 0x90`) |
| `"eco"` | 節能運行 | 若手動操作底層設定 eco，`Byte 14 bit5 = 1` |

---

## 四、HA Climate YAML 設定（最終版 - 不依賴 MQTT In）

這裡使用 `optimistic: true` 將 MQTT Climate 變為完美的虛擬狀態機。

```yaml
# mqtt_climates.yaml
climate:
  - name: "主臥華菱冷氣"  # 這個實例將給 VTherm 作為底層控制對象
    unique_id: "hawrin_ac_master"
    optimistic: true      # 關鍵：開啟樂觀模式，UI 操作後立刻改變狀態

    modes: ["off", "cool", "heat", "dry", "fan_only", "auto"]
    # ⚠️警告：這裡的順序必須嚴格由小排到大，否則 VTherm 的 Auto-Fan 會完全亂掉！
    fan_modes: ["auto", "off", "low", "medium", "high"]
    swing_modes: ["off", "vertical", "horizontal", "both"]
    preset_modes: ["boost", "eco"]

    min_temp: 16
    max_temp: 30
    temp_step: 1.0
    temperature_unit: "C"

    # 因為開啟了 optimistic，我們給予 dummy topic 即可，HA 內部會維護狀態
    mode_command_topic:         "dummy/hawrin/ac/mode"
    temperature_command_topic:  "dummy/hawrin/ac/temp"
    fan_mode_command_topic:     "dummy/hawrin/ac/fan"
    swing_mode_command_topic:   "dummy/hawrin/ac/swing"
    preset_mode_command_topic:  "dummy/hawrin/ac/preset"
```

---

## 五、Node-RED 純 HA 事件驅動架構

放棄複雜的 MQTT In 節點組合，改用單一的 HA 事件監聽節點：

```text
[HA 節點 (trigger: state): 監聽娛樂室冷氣遙控面板]
  │ (監聽 climate.hawrin_ac_master)
  │ (設定為可抓取任何屬性變更，解決單純 events: state 抓不到微調溫度的問題)
  ↓
[Function 節點: 華菱冷氣_狀態解析與IR組裝] (2 個輸出端)
  │ 1. 取得 msg.data.new_state (包含 state 與 attributes)
  │ 2. 判斷 boost / eco，設定對應的原生特徵碼 (不竄改面板傳來的溫度與風速)
  │ 3. 互斥檢查：若在 boost/eco 狀態下被手動調整參數，從「輸出端 2」呼叫 HA 切掉面板狀態
  │ 4. 比對前次狀態處理電源與擺風的 Toggle (單鍵切換) 機制
  │ 5. 組裝 21-Byte 陣列，並計算 Byte 13 (CS1) 與 Byte 20 (CS2)
  ├── (輸出端 2) ──→ [Call Service 節點: 呼叫 climate.set_preset_mode 設為 none]
  │
  └── (輸出端 1) ──→ [Function 節點: Tuya LZ77 Base64 壓縮轉譯]
                       │ 1. 將 21 Byte 轉為實體波形微秒陣列 (加入區塊分隔空檔)
                       │ 2. 執行 Tuya 特規 LZ77 串流壓縮
                       │ 3. 輸出 Base64 編碼字串
                       ↓
                   [MQTT Out: 發送給 娛樂室_紅外線發射器]
                       │ (發送給實體發射器)
                       ↓
                     冷氣執行
```

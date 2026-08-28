/**
 * 華菱冷氣 IR 狀態轉譯與組裝 (21-Byte)
 * 輸入: HA 的 trigger: state 節點輸出 (msg.data.new_state)
 * 輸出端 1: msg.payload 為 21 Byte 的數值陣列 (送給 Zigbee2MQTT)
 * 輸出端 2: 用來發送 HA service 呼叫，用以解除 Boost/Eco 狀態
 */

const newState = msg.data.event.new_state;
if (!newState) return null;

const state = newState.state; // 'off', 'cool', 'heat', 'dry', 'fan_only', 'auto'
const attrs = newState.attributes || {};


// ==========================================
// 1. 抓取舊狀態 (用於比對互斥邏輯)
// ==========================================
let oldStateObj = msg.data.event.old_state;
let oldHvac = oldStateObj.state || 'off';
let oldTemp = oldStateObj.attributes.temperature || 26;
let oldFan = oldStateObj.attributes.fan_mode || 'auto';
let oldPreset = oldStateObj.attributes.preset_mode || 'none';

let newHvac = state;
let newTemp = attrs.temperature || 26;
let newFan = attrs.fan_mode || 'auto';
let newPreset = attrs.preset_mode || 'none';

// ==========================================
// 2. 處理 Boost / Eco 的互斥與取消邏輯
// ==========================================
let cancelPreset = false;


// 已經在 Boost 模式下：若使用者調整了溫度、風速或模式，自動解除 Boost
if (oldPreset === 'boost' && newPreset === 'boost') {
  if (newTemp !== oldTemp || newFan !== oldFan || newHvac !== oldHvac) {
    cancelPreset = true;
  }
}
// 已經在 Eco 模式下：若使用者調整了風速或模式，自動解除 Eco
else if (oldPreset === 'eco' && newPreset === 'eco') {
  if (newFan !== oldFan || newHvac !== oldHvac) {
    cancelPreset = true;
  }
}

// 如果需要解除預設模式，直接從輸出端 2 送出呼叫給 HA，並中止本次 IR 發射
// 等 HA 狀態變回 none 後，會自動再觸發一次此節點，那時再發射正確的 IR
if (cancelPreset) {
  return [null, {
    payload: {
      action: "climate.set_preset_mode",
      target: {
        entity_id: [newState.entity_id]
      },
      data: {
        preset_mode: "none"
      }
    }
  }];
}


// ==========================================
// 3. 電源切換邏輯 (Toggle)
// ==========================================
let currentPower = (newHvac === 'off') ? 'off' : 'on';
let lastPower = (oldHvac === 'off') ? 'off' : 'on';
let power_toggle = 0;

if (currentPower !== lastPower) {
  power_toggle = 1;
}

if (currentPower === 'off' && power_toggle === 0) {
  return null; // 已經關機，不處理其他屬性調整
}

// ==========================================
// 4. 模式、溫度、風速對應
// ==========================================
let op_mode = 2; // cool
switch (newHvac) {
  case 'heat': op_mode = 0; break;
  case 'auto': op_mode = 1; break;
  case 'cool': op_mode = 2; break;
  case 'dry': op_mode = 3; break;
  case 'fan_only': op_mode = 4; break;
}

let target_temp = newTemp;
let fan_mode = newFan;
let turbo_mode = 0x00;
let eco_mode_flag = 0;

// ==========================================
// 5. 根據 Boost/Eco 設定特徵碼旗標
// ==========================================
/* 
 * 依照指示：不需要在 IR 封包中手動塞入 16 度與 High 風速。
 * 只要設定原生的 Turbo/Eco 旗標，冷氣實體就會自動處理。
 */
if (newPreset === 'boost') {
  if (newHvac === 'heat' || newHvac === 'cool') {
    turbo_mode = 0x90; // 設定 Turbo 特徵碼
  }
} else if (newPreset === 'eco') {
  if (newHvac === 'heat' || newHvac === 'cool') {
    eco_mode_flag = 1; // 設定 Eco 特徵碼
  }
}

target_temp = Math.max(16, Math.min(30, target_temp));
let temp_val = target_temp - 16;

let fan_speed_base = 0;
let silent_mode = 0;
switch (fan_mode) {
  case 'auto': fan_speed_base = 0; silent_mode = 0; break;
  case 'high': fan_speed_base = 1; silent_mode = 0; break;
  case 'low': fan_speed_base = 2; silent_mode = 0; break;
  case 'medium': fan_speed_base = 3; silent_mode = 0; break;
  case 'off': fan_speed_base = 3; silent_mode = 1; break;
}

// ==========================================
// 6. 擺風對應 (Toggle 機制)
// ==========================================
let target_swing = attrs.swing_mode || 'off';
let current_swing = oldStateObj.attributes.swing_mode || 'off';
let swing_trigger = 0x00;

if (target_swing !== current_swing) {
  let target_v = (target_swing === 'vertical' || target_swing === 'both');
  let target_h = (target_swing === 'horizontal' || target_swing === 'both');
  let curr_v = (current_swing === 'vertical' || current_swing === 'both');
  let curr_h = (current_swing === 'horizontal' || current_swing === 'both');

  if (target_v !== curr_v) swing_trigger |= 0x40;
  if (target_h !== curr_h) swing_trigger |= 0x80;
}

// ==========================================
// 7. 陣列組裝與校驗碼
// ==========================================
let bytes = new Array(21).fill(0);
bytes[0] = 0x83; bytes[1] = 0x06;
bytes[2] = (fan_speed_base & 0x03) | ((power_toggle & 0x01) << 2);
bytes[3] = (op_mode & 0x0F) | ((temp_val & 0x0F) << 4);
bytes[4] = (op_mode === 1) ? 0x80 : 0x00;
bytes[5] = turbo_mode;

let d = new Date();
bytes[6] = (d.getHours() & 0x1F) | (0x02 << 6);
bytes[7] = (d.getMinutes() & 0x3F);
bytes[8] = swing_trigger;

bytes[14] = ((silent_mode & 0x01) << 2) | ((eco_mode_flag & 0x01) << 5);

let function_code = 0x00;
if (power_toggle) function_code = 0x01;
else if (newPreset === 'boost') function_code = 0x04;
else if (newPreset === 'eco') function_code = 0x0C;
else if (swing_trigger & 0x40) function_code = 0x07;
else if (swing_trigger & 0x80) function_code = 0x08;
else if (newTemp !== oldTemp) function_code = 0x02;
else if (newHvac !== oldHvac) function_code = 0x06;
else if (newFan !== oldFan) function_code = 0x11;
else if (op_mode === 1) function_code = 0x17;
bytes[15] = function_code;
bytes[18] = 0x08;

let cs1 = 0; for (let i = 0; i < 13; i++) cs1 ^= bytes[i];
bytes[13] = cs1 ^ 0x85;

let cs2 = 0; for (let i = 14; i <= 19; i++) cs2 ^= bytes[i];
bytes[20] = cs2;
// ==========================================
// 8. 產生人類易讀的 Debug 結構
// ==========================================
let hexStr = bytes.map(b => b.toString(16).padStart(2, '0').toUpperCase());
let ir_decoded = {
  block_A: {
    "Byte0_1 (特徵碼)": "83 06",
    "Byte2 (風速與電源)": `fan_speed_base=${fan_speed_base}, power_toggle=${power_toggle}`,
    "Byte3 (模式與溫度)": `mode=${op_mode}, temp_high=${temp_val} (${target_temp}度)`,
    "Byte4 (全自動旗標)": bytes[4] === 0x80 ? "0x80 (Auto)" : "0x00",
    "Byte5 (強力運行)": turbo_mode === 0x90 ? "0x90 (Turbo On)" : "0x00"
  },
  block_B: {
    "Byte6_7 (時間)": `${d.getHours()}:${d.getMinutes().toString().padStart(2, '0')}`,
    "Byte8 (擺風觸發)": swing_trigger === 0x40 ? "0x40 (垂直)" : (swing_trigger === 0x80 ? "0x80 (水平)" : "0x00"),
    "Byte13 (校驗碼1)": "0x" + bytes[13].toString(16).padStart(2, '0').toUpperCase()
  },
  block_C: {
    "Byte14 (靜音與節能)": `silent_mode=${silent_mode}, eco_mode=${eco_mode_flag}`,
    "Byte15 (按鍵代碼)": "0x" + function_code.toString(16).padStart(2, '0').toUpperCase(),
    "Byte20 (校驗碼2)": "0x" + bytes[20].toString(16).padStart(2, '0').toUpperCase()
  },
  hex_format: `${hexStr.slice(0, 6).join(' ')} | ${hexStr.slice(6, 14).join(' ')} | ${hexStr.slice(14, 21).join(' ')}`
};

// ==========================================
// 9. 動態路由設定 (根據冷氣實體分發 MQTT Topic)
// ==========================================
const topicMap = {
  'climate.hawrin_ac_master': 'zigbee2mqtt/主臥室紅外線/set/ir_code_to_send',
  'climate.hawrin_ac_entertainment': 'zigbee2mqtt/娛樂室紅外線/set/ir_code_to_send'
};
// 抓取觸發事件的 entity_id 來決定發射器
let targetTopic = topicMap[newState.entity_id] || 'zigbee2mqtt/預設紅外線/set/ir_code_to_send';

return [{ payload: bytes, ir_decoded: ir_decoded, topic: targetTopic }, null];

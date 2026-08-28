/**
 * HERAN 風扇 IR 狀態轉譯與發射 (相對控制)
 * 輸入: HA 的 trigger: state 節點輸出 (msg.data.event.new_state, msg.data.event.old_state)
 * 輸出: 多個 base64 IR payload，送給 Zigbee2MQTT
 */

// 若沒有新舊狀態（可能不是由 HA events: state 觸發的），就停止處理
if (!msg.data || !msg.data.event || !msg.data.event.new_state || !msg.data.event.old_state) return null;

const newState = msg.data.event.new_state;
const oldState = msg.data.event.old_state;

const IR_CODES = {
    power: "BXIjyBE7AuAHAQGgBoADwAHAD8AHwAHgBw9AAUAT4AMBQA/gAwNAAeAHDwdsm3Ij/gg7Ag==",
    light: "BXUj0BE6AuAHAQGjBoADwAHAD8AHwAHgFw9AAcAjQAfAAUALwANAAQ9nm3Uj/wg6Av//dSP/CDoC",
    speed_down: "BW4jpBE8AuAHAQGlBoADwAHAD8AHwAHAD+ADB+AHAUAb4AMBQA/gAwNAAQ96m24j2wg8Av//biPbCDwC",
    speed_up: "BXsjrxE9AuAHAQGgBoADwAHAD8AHwAHgAw/gAwvgAwHgBxfAD8AHQAEJmpt7I+0IPQL//+ACBwIIPQI=",
    timer_on: "BYAjyBE6AuAHAQGmBoADwAHAD8AHwAHAD0AHQAHgBwdAAeAHE+ADD8ALCX6bgCPUCDoC///gAgcCCDoC",
    timer_off: "BX4jrxE8AuAHAQGlBoADwAHAD8AHwAHgDw9AF8ABQAvAA+ADAeADEw97m34j6Ag8Av//fiPoCDwC",
    mode: "BX8jqhE6AuAHAQGlBoADwAHAD8AHwAHAD8AH4AsBQBvAAUAL4AcDQAEPlZt/I/MIOgL//38j8wg6Ag==",
    swing: "BZEjoxE8AuAHAQGiBoADwAHAD8AHwAHAD0AHQAHAB+ADAcAT4AMHQAvAA0ABD3mbkSPaCDwC//+RI9oIPAI="
};

let msgs = [];
const entityId = newState.entity_id;
const targetTopic = 'zigbee2mqtt/主臥室紅外線/set/ir_code_to_send'; // 請依據您的 MQTT 環境修改此 Topic

function createIrMsg(code) {
    // Zigbee2MQTT 的 Tuya IR 通常接受 JSON 格式：{"ir_code_to_send": "base64_code"}
    // 或是直接接收 string。依照您原本冷氣環境，請確認 payload 格式。
    return {
        payload: code, 
        topic: targetTopic
    };
}

// 1. 處理 Fan 的主要狀態 (開關、風速、模式)
if (entityId === 'fan.heran_fan_master') {
    // 開關切換
    if (newState.state !== oldState.state) {
        msgs.push(createIrMsg(IR_CODES.power));
    }

    // 風速切換 (只有在狀態改變時發送，關機時亦可改變預設但實體遙控無此功能，這裡我們仍送出 IR 嘗試同步)
    if (newState.attributes.percentage !== oldState.attributes.percentage) {
        let newSpeed = Math.round((newState.attributes.percentage || 0) * 0.12);
        let oldSpeed = Math.round((oldState.attributes.percentage || 0) * 0.12);
        
        // 確保範圍在 1~12
        newSpeed = Math.max(1, Math.min(12, newSpeed));
        oldSpeed = Math.max(1, Math.min(12, oldSpeed));

        if (newSpeed > oldSpeed) {
            let diff = newSpeed - oldSpeed;
            for (let i = 0; i < diff; i++) {
                msgs.push(createIrMsg(IR_CODES.speed_up));
            }
        } else if (newSpeed < oldSpeed) {
            let diff = oldSpeed - newSpeed;
            for (let i = 0; i < diff; i++) {
                msgs.push(createIrMsg(IR_CODES.speed_down));
            }
        }
    }

    // 模式切換
    if (newState.attributes.preset_mode !== oldState.attributes.preset_mode) {
        // 模式切換是循環的：無(normal) -> 自然風(nature) -> 睡眠風(sleep)
        const modes = ['normal', 'nature', 'sleep'];
        let oldIdx = modes.indexOf(oldState.attributes.preset_mode || 'normal');
        let newIdx = modes.indexOf(newState.attributes.preset_mode || 'normal');
        if (newIdx !== -1 && oldIdx !== -1) {
            let diff = newIdx - oldIdx;
            if (diff < 0) diff += 3;
            for (let i = 0; i < diff; i++) {
                msgs.push(createIrMsg(IR_CODES.mode));
            }
        }
    }
    
    // 擺頭切換
    if (newState.attributes.oscillating !== oldState.attributes.oscillating) {
        msgs.push(createIrMsg(IR_CODES.swing));
    }
}

// 2. 處理獨立的開關與按鈕 (燈光、預約、定時)
else if (entityId === 'light.heran_fan_master_light') {
    if (newState.state !== oldState.state) {
        msgs.push(createIrMsg(IR_CODES.light));
    }
}
else if (entityId === 'button.heran_fan_master_timer_on') {
    if (newState.state !== oldState.state) {
        msgs.push(createIrMsg(IR_CODES.timer_on));
    }
}
else if (entityId === 'button.heran_fan_master_timer_off') {
    if (newState.state !== oldState.state) {
        msgs.push(createIrMsg(IR_CODES.timer_off));
    }
}

// Node-RED 的特性：如果返回 [ [msg1, msg2] ]，會將這些 msg "依序" 從第一個輸出埠送出
// 強烈建議在此 Function 節點之後，加上一個 Delay 節點 (限制速率，例如 1 條訊息 / 每 500ms)，以免 Zigbee 發射器卡死。
if (msgs.length > 0) {
    return [msgs]; 
}

return null;

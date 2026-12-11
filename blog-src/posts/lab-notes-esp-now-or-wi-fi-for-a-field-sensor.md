---
title: Lab notes: ESP-NOW or Wi-Fi for a field sensor?
theme: robotics
section: firmware
type: lab
date: 2024-07-16
summary: A battery sensor that wakes, sends one reading and sleeps spends most of its energy joining Wi-Fi. ESP-NOW skips the joining. Here is when that trade is worth it, and the catches that come with it.
tags: ESP32, ESP-NOW, Wi-Fi, battery, low power, firmware
---
Picture two ways to pass a note across a field. You can walk to the farmhouse, knock, wait to be let in, find the right person and hand it over. Or you can shout it to someone standing at the gate, who already knows where it goes.

That is Wi-Fi against ESP-NOW for a small battery sensor.

**For a sensor that wakes, sends a few bytes and sleeps, use ESP-NOW to a gateway. Use Wi-Fi when the device needs to talk to the internet itself.**

## Where the battery goes

A sleeping ESP32 draws very little. The cost is in the time the radio is on. With Wi-Fi, every wake means scanning, joining the network, getting an address, often a TLS handshake and then the actual message. That can keep the radio busy for a second or more. The reading itself is a tiny part of it.

ESP-NOW has no joining. The ESP32 wakes, turns on the radio on a known channel, sends one frame to a known address and goes back to sleep. The radio is on for a small fraction of the time.

| | Wi-Fi | ESP-NOW |
|---|---|---|
| Joining a network | Every wake, unless you keep the connection up | None |
| Radio time per reading | Long | Short |
| Talks to the internet | Directly | Only through a gateway |
| Message size | Whatever you need | Small frames |
| Delivery confirmation | From your server, if you ask for it | Only that the next radio heard it |
| Setup | SSID and password | Gateway address and channel |

## A minimal sender

```c
#include <string.h>
#include "esp_now.h"
#include "esp_wifi.h"
#include "nvs_flash.h"

#define GATEWAY_CHANNEL 6
static const uint8_t GATEWAY[6] = {0x24, 0x6F, 0x28, 0xAA, 0xBB, 0xCC};

typedef struct __attribute__((packed)) {
    uint32_t seq;        /* from a counter kept in NVS */
    int16_t  temp_c10;   /* 21.5 °C is sent as 215 */
    uint16_t batt_mv;
} reading_t;

void send_reading(uint32_t seq, int16_t temp_c10, uint16_t batt_mv)
{
    nvs_flash_init();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    esp_wifi_init(&cfg);
    esp_wifi_set_mode(WIFI_MODE_STA);
    esp_wifi_start();
    esp_wifi_set_channel(GATEWAY_CHANNEL, WIFI_SECOND_CHAN_NONE);

    esp_now_init();
    esp_now_peer_info_t peer = {0};
    memcpy(peer.peer_addr, GATEWAY, 6);
    peer.channel = GATEWAY_CHANNEL;
    peer.ifidx = WIFI_IF_STA;
    esp_now_add_peer(&peer);

    reading_t r = { .seq = seq, .temp_c10 = temp_c10, .batt_mv = batt_mv };
    esp_now_send(GATEWAY, (const uint8_t *)&r, sizeof r);
}
```

Keep the payload packed and small, and send integers rather than text. The sequence number comes from a counter that survives deep sleep, like the one in [an ESP32 boot counter that survives reboots](../lab-notes-an-esp32-boot-counter-that-survives-reboots/). The gateway uses it to spot gaps and duplicates.

Register a send callback as well. It tells you whether the gateway's radio heard the frame, which is useful for retries.

## The catches

**The channel has to match.** The gateway is usually also connected to Wi-Fi, and one radio can only sit on one channel. So the gateway follows the router's channel, and every sensor has to send on that same channel. If someone changes the router's channel, the sensors go quiet. Either fix the router's channel, or have sensors try the other channels when they stop hearing back.

**"Sent" is not "stored".** The confirmation only means the gateway's radio received the frame. The gateway can still crash before passing it on. If every reading matters, have the gateway number what it forwards and let the cloud notice gaps in the sequence.

**Small frames.** ESP-NOW frames are small. Fine for a reading, not for a log file or a firmware update.

**A limited peer list.** Each device can only keep a limited number of paired peers, fewer with encryption on. A gateway serving many sensors should accept frames from any sender and check them itself.

**Encryption is optional.** It is off unless you set keys. If the data matters, turn it on, or sign the payload.

## When Wi-Fi is the better choice

- The device is mains powered, so the cost of joining doesn't matter.
- It needs to reach a cloud service directly, for example for its own certificate and identity.
- It sends large data, or receives firmware updates often.
- There is no sensible place for a gateway.

You can also make Wi-Fi cheaper: a static address, a saved channel and access point, and keeping the TLS session short. That narrows the gap, but it does not close it.

## Things to remember

- On a battery sensor, joining Wi-Fi often costs more energy than sending the reading. ESP-NOW skips that part.
- Every sensor must send on the gateway's channel, and the gateway follows the router. Plan for that channel changing.
- A send confirmation only means the next radio heard it. Use a sequence number to find out what really arrived.
- Keep payloads small and packed. ESP-NOW is for readings, not files.
- If the device has power and needs the internet directly, plain Wi-Fi is simpler.

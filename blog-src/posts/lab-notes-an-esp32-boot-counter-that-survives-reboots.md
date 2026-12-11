---
title: Lab notes: an ESP32 boot counter that survives reboots
theme: robotics
section: firmware
type: lab
date: 2023-07-06
summary: A sequence number starts again at zero every time a device reboots. A boot counter kept in flash tells the platform a restart from a replay, and it takes a dozen lines of ESP-IDF code.
tags: ESP32, ESP-IDF, NVS, firmware, sequence numbers, telemetry
---
A device that numbers its messages 1, 2, 3 has a problem the moment it reboots: it starts again at 1. To the platform, message 1 after a reboot looks just like an old message 1 arriving late.

The fix is a second number that only goes up: a **boot counter**. Every message carries both, as *(boot, sequence)*. The sequence lives in memory and starts at zero. The boot counter lives in flash and goes up by one on every start. Together they never repeat.

## Keeping it in flash

On an ESP32, the place for this is NVS, the small key-value store in flash that survives power loss. With ESP-IDF:

```c
#include "nvs_flash.h"
#include "nvs.h"

uint32_t next_boot_number(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());   // note: this also wipes the counter
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);

    nvs_handle_t h;
    ESP_ERROR_CHECK(nvs_open("telemetry", NVS_READWRITE, &h));
    uint32_t boot = 0;
    nvs_get_u32(h, "boot", &boot);            // stays 0 on the very first boot
    boot++;
    ESP_ERROR_CHECK(nvs_set_u32(h, "boot", boot));
    ESP_ERROR_CHECK(nvs_commit(h));
    nvs_close(h);
    return boot;
}
```

Call it once at startup, keep the result, and send it with every message.

## Things I learned the hard way

- **Write once per boot, never per message.** Flash wears out. NVS spreads the writes around, but writing on every message still eats into the chip's life for no reason.
- **RTC memory is not enough.** It survives deep sleep but not a power cut. NVS survives both.
- **An erase resets the counter.** The fallback above wipes NVS, and so does a full flash erase when you reflash. The counter drops back to 1, and the platform sees a boot number going backwards. Decide what that means on the platform side: I treat it as the start of a new life for the device, and log it, rather than throwing its messages away as stale.

For what the platform does with these two numbers, see [Out-of-order events quietly corrupt your digital twin](../out-of-order-events-and-the-digital-twin/).

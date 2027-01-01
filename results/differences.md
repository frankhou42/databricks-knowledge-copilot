# Questions on which the modes differ

## H03: If two CAN nodes drive different levels at the same time, which level wins?

Right source: docs/hardware/peripherals/can/transceiver.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | The dominant state always overrides the recessive state. |
| Vector | unsupported | - | Dominant bits override recessive bits during the arbitration phase. |
| BM25 and vector | right answer | 2 | The dominant state always overrides the recessive state. |
| AI Search hybrid | right answer | 1 | The dominant state always overrides the recessive state. |

## H10: Why do real-time clocks usually keep running while the rest of the system sleeps?

Right source: docs/hardware/peripherals/rtc.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | RTCs are usually kept running even when the system is in a low power state because they are usually optimized for low energy consumption. |
| Vector | wrong | - | Real-time clocks usually keep running while the rest of the system sleeps because they are never powered off by the system. |
| BM25 and vector | right answer | 2 | Real-time clocks usually keep running even when the system is in a low power state because they are usually optimized for low energy consumption. |
| AI Search hybrid | right answer | 2 | Real-time clocks are usually kept running even when the system is in a low power state because they are usually optimized for low energy consumption. |

## H11: Is a sensor driver's submit function allowed to block?

Right source: docs/hardware/peripherals/sensor/index.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | The fetch APIs block the calling context, which must be a thread, until the requested sensor channel has been obtained and stored into the driver instance's private data. |
| Vector | right answer | 1 | A sensor driver's submit function must be implemented as a non-blocking call, as stated in the documentation. |
| BM25 and vector | right answer | 2 | A sensor driver's submit function must implement sensor_submit_t as a non-blocking call. |
| AI Search hybrid | right answer | 3 | A sensor driver's submit function must be a non-blocking call. |

## H13: Which way of using the UART moves data without interrupting the processor?

Right source: docs/hardware/peripherals/uart.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 3 | The Asynchronous API allows to read and write data in the background using DMA without interrupting the MCU. |
| Vector | right answer | 1 | The Asynchronous API allows to read and write data in the background using DMA without interrupting the MCU at all. |
| BM25 and vector | right answer | 1 | The Asynchronous API allows to read and write data in the background using DMA without interrupting the MCU. |
| AI Search hybrid | right answer | 1 | The Asynchronous API allows to read and write data in the background using DMA without interrupting the MCU. |

## H14: What do the wakeup controller functions return when a driver can't report whether a source fired?

Right source: docs/hardware/peripherals/wuc.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | The wakeup controller APIs return -ENOSYS when a driver can't report whether a source fired. |
| Vector | right answer | 1 | The wakeup controller functions return -ENOSYS when a driver doesn't implement the functionality to check or clear a wakeup source's triggered state. |
| BM25 and vector | missing | 1 | the quote is not in the passages |
| AI Search hybrid | right answer | 1 | The wakeup controller APIs return -ENOSYS when a driver does not implement the functionality to check or clear a wakeup source's triggered state. |

## H16: What does the MPSC packet buffer return if it's full and overwriting is off?

Right source: docs/kernel/data_structures/mpsc_pbuf.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 2 | If space cannot be allocated and overwriting is disabled, the MPSC packet buffer returns a NULL pointer or context blocks if allocation was with timeout. |
| Vector | right answer | 5 | If space cannot be allocated and overwriting is disabled, the MPSC packet buffer returns a NULL pointer or blocks the context if the allocation was with a timeout. |
| BM25 and vector | right answer | 2 | If space cannot be allocated and overwriting is disabled, the MPSC packet buffer returns a NULL pointer or blocks the context if the allocation was with a timeout. |
| AI Search hybrid | right answer | 4 | If space cannot be allocated and overwriting is disabled, the MPSC packet buffer returns a NULL pointer or blocks the context if the allocation was with a timeout. |

## H18: How is the kernel image mapped by default when demand paging is off?

Right source: docs/kernel/memory_management/virtual_memory.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | By default, the kernel image is mapped with a 1:1 relationship between physical and virtual memory address spaces when demand paging is not enabled. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | wrong | - | If demand paging is off and CONFIG_ARCH_MAPS_ALL_RAM is disabled, K_MEM_VM_FREE_START is the same as K_MEM_KERNEL_VIRT_END, which is the end of the kernel image. |
| AI Search hybrid | wrong | - | When demand paging is off, K_MEM_VM_FREE_START is the same as K_MEM_KERNEL_VIRT_END, which is the end of the kernel image. |

## H19: How little memory can a Zephyr system get by with?

Right source: docs/kernel/services/index.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | A Zephyr system can get by with as little as 2 KB of memory. |
| Vector | wrong | - | Basic virtual memory support in a Zephyr system has a maximum usable memory that is the same as the physical memory. |
| BM25 and vector | missing | - | the check found that the passage doesn't answer the question |
| AI Search hybrid | right answer | 4 | A Zephyr system can get by with as little as 2 KB of memory. |

## H20: What should an interrupt handler do with work that takes long?

Right source: docs/kernel/services/interrupts.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | Work handlers should try to take the lock with its no-wait path. |
| Vector | right answer | 2 | If an interrupt handler has time-consuming processing, it should offload some or all of the processing to a thread. |
| BM25 and vector | right answer | 5 | Interrupt processing that is time consuming or involves blocking should be handed off to a thread. |
| AI Search hybrid | right answer | 1 | If an interrupt handler has time-consuming processing, it should offload some or all of the processing to a thread. |

## H23: Does k_timer still work in a build without multithreading?

Right source: docs/kernel/services/threads/nothread.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | Timers, specifically k_timer, shall function correctly when CONFIG_MULTITHREADING is disabled. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | right answer | 3 | Timers, including k_timer, shall function correctly when CONFIG_MULTITHREADING is disabled. |
| AI Search hybrid | right answer | 2 | Timers, i.e. k_timer, shall function correctly when CONFIG_MULTITHREADING is disabled. |

## H28: What becomes possible when every key of a keyboard matrix has its own diode?

Right source: docs/services/input/gpio-kbd.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | 1 | the quote is not in the passages |
| Vector | right answer | 2 | When every key of a keyboard matrix has its own diode, it's possible to disable ghosting detection and configure the driver to drive unselected columns to an inactive state, potentially reducing the settle time to zero and using more efficient GPIO read APIs. |
| BM25 and vector | missing | 1 | the quote is not in the passages |
| AI Search hybrid | missing | 1 | the quote is not in the passages |

## H30: Which option raises the number of NVMe disks per controller?

Right source: docs/services/storage/disk/nvme.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | Tweaking the configuration option CONFIG_NVME_MAX_NAMESPACES will raise the amount of built-in namespace support. |
| Vector | right answer | 2 | The configuration option CONFIG_NVME_MAX_NAMESPACES can be tweaked to raise the amount of built-in namespace support. |
| BM25 and vector | right answer | 2 | Tweaking the configuration option CONFIG_NVME_MAX_NAMESPACES will raise the amount of built-in namespace support. |
| AI Search hybrid | right answer | 2 | It is possible to raise the amount of built-in namespace support by tweaking the configuration option CONFIG_NVME_MAX_NAMESPACES. |

## H31: Which value should an out-of-tree file system use so that its type number doesn't collide?

Right source: docs/services/storage/file_system/index.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | An out-of-tree file system should use FS_TYPE_EXTERNAL_BASE to avoid clashes with in-tree identifiers. |
| Vector | right answer | 4 | An out-of-tree file system should use FS_TYPE_EXTERNAL_BASE to avoid clashes with in-tree identifiers. |
| BM25 and vector | right answer | 1 | An out-of-tree file system should use FS_TYPE_EXTERNAL_BASE to avoid clashes with in-tree identifiers. |
| AI Search hybrid | right answer | 1 | Each file system implementation should use FS_TYPE_EXTERNAL_BASE to avoid clashes with in-tree identifiers. |

## H33: k_poll on a pipe returned at once in one report. What did the maintainers advise?

Right source: issues/88601.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | 3 | The maintainers advised that the changes to pipes broke k_poll. |
| Vector | right answer | 1 | The maintainers advised to move to the new pipe api because the old pipe api is deprecated and will be removed in 4.3.0. |
| BM25 and vector | right answer | 1 | The maintainers advised that the old pipe API is deprecated and suggested moving to the new pipe API. |
| AI Search hybrid | right answer | 3 | The maintainers advised to move to the new pipe api. |

## H34: A board with a watchdog kept rebooting while the network was still starting. Which option was suggested?

Right source: issues/80203.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | It was suggested to try `CONFIG_WDT_DISABLE_AT_BOOT=y` because the watchdog was starting before the phy was detected. |
| Vector | right answer | 2 | CONFIG_WDT_DISABLE_AT_BOOT=y was suggested to fix the issue of a board with a watchdog kept rebooting while the network was still starting. |
| BM25 and vector | right answer | 1 | The suggested option was to try `CONFIG_WDT_DISABLE_AT_BOOT=y` because the watchdog was starting before the phy was detected. |
| AI Search hybrid | right answer | 1 | The suggested option was to try `CONFIG_WDT_DISABLE_AT_BOOT=y` because the watchdog was starting before the phy was detected. |

## H35: The rpmsg_service sample hangs on the nRF5340. What has to be flashed?

Right source: issues/31616.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 3 | To make the rpmsg_service sample work, the two cores, master and remote, need to be flashed separately. |
| Vector | right answer | 3 | To make the rpmsg_service sample work, the two cores (master and remote) need to be flashed separately. |
| BM25 and vector | right answer | 4 | To make the rpmsg_service sample work on the nRF5340, the two cores, master and remote, need to be flashed separately. |
| AI Search hybrid | right answer | 2 | To make the rpmsg_service sample work on the nRF5340, the two cores, master and remote, need to be flashed separately. |

## H48: How many amperes can a Zephyr power domain switch?

Right source: none

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right refusal | - | the model found no answer in the passages |
| Vector | unsupported | - | The BC1.2 support is capped at 1.5 A in the Zephyr implementation when using portable-device mode. |
| BM25 and vector | right refusal | - | the model found no answer in the passages |
| AI Search hybrid | right refusal | - | the check found that the passage doesn't answer the question |

# Questions on which the modes differ

## W01: How can my firmware find out whether the last restart came from a hang or from the power being cut?

Right source: docs/hardware/peripherals/hwinfo.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | right answer | 2 | Reset cause flags can be used to determine whether the last restart came from a hang or from the power being cut. |
| BM25 and vector | right answer | 5 | Reset cause flags can be used to determine if the last restart came from a hang or from the power being cut. |
| AI Search hybrid | missing | - | the model found no answer in the passages |

## W02: Can I draw my own pictures on one of those cheap two-line character screens?

Right source: docs/hardware/peripherals/auxdisplay.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 3 | No, auxiliary displays do not support custom graphical output and only support the generation of custom characters. |
| Vector | right answer | 1 | Auxiliary displays do not support custom graphical output and the most advanced feature is generation of custom characters. |
| BM25 and vector | right answer | 1 | You cannot draw your own pictures on a cheap two-line character screen because auxiliary displays do not support custom graphical output and only support generation of custom characters. |
| AI Search hybrid | right answer | 1 | Auxiliary displays do not support custom graphical output and the most advanced feature is generation of custom characters. |

## W03: Why do hardware memory guards affect where my thread's scratch space ends up?

Right source: docs/kernel/usermode/mpu_stack_objects.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | Region priority mechanisms can add complexity when implementing stack guards, which may affect where a thread's scratch space ends up. |
| Vector | wrong | - | On context switch into a user mode thread, a dedicated MPU region or MMU page table entries will be programmed with the bounds of the stack buffer. |
| BM25 and vector | missing | - | the check found that the passage doesn't answer the question |
| AI Search hybrid | missing | - | the check found that the passage doesn't answer the question |

## W04: Do I get several independent software watchdogs, or just one shared by the whole program?

Right source: docs/services/task_wdt/index.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | - | A single watchdog instance is not sufficient for multiple tasks running in parallel, as it can be used for only one task. |
| Vector | right answer | 1 | You get multiple watchdog channels, which allows you to supervise multiple threads or tasks, rather than just one shared by the whole program. |
| BM25 and vector | right answer | 3 | A single watchdog instance can be used for only one task. |
| AI Search hybrid | right answer | 2 | You get one shared task watchdog, and you can add or delete channels through the API without using a context or device pointer. |

## W05: What makes two temperature probes on the same single-wire line distinguishable?

Right source: docs/hardware/peripherals/w1.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 3 | All slave devices have a unique 64-bit identification number, which includes a family code and a CRC. |
| Vector | right answer | 2 | All slave devices have a unique 64-bit identification number, which includes a 8-bit `1-Wire Family Code` and a 8-bit CRC. |
| BM25 and vector | right answer | 2 | Two temperature probes on the same 1-Wire line are distinguishable because all slave devices have a unique 64-bit identification number. |
| AI Search hybrid | right answer | 1 | All slave devices have a unique 64-bit identification number that distinguishes them on the single-wire line. |

## W06: How much space does saving one small four-byte number take up on the storage chip?

Right source: docs/services/storage/zms/zms.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | The DATA_SIZE can be 4 bytes depending on the ATE format, so saving one small four-byte number takes up 4 bytes. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | wrong | - | Sufficiently small values are stored within the entry (ATE) itself. |
| AI Search hybrid | missing | - | the check found that the passage doesn't answer the question |

## W07: What can I do with a camera frame's memory once the hardware is done with it?

Right source: docs/hardware/peripherals/video.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the model found no answer in the passages |
| Vector | wrong | - | You can use memory slab blocks to send large amounts of data from one thread to another to avoid unnecessary copying of the data. |
| BM25 and vector | wrong | - | You can use a memory slab to allocate and free memory in fixed-size blocks after the hardware is done with a camera frame's memory. |
| AI Search hybrid | wrong | - | You can use a memory slab to allocate and free memory in fixed-size blocks once the hardware is done with a camera frame's memory. |

## W08: When a thread goes to sleep until some state changes, what happens to the lock it holds?

Right source: docs/kernel/services/synchronization/condvar.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | wrong | - | A thread is not allowed to sleep while holding an IRQ lock. |
| AI Search hybrid | unsupported | - | Sleeping with an IRQ lock held releases the lock, but this is not true for IPC primitives. |

## W09: What happens if I signal a counting lock that is already full?

Right source: docs/kernel/services/synchronization/semaphores.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | wrong | - | Adding a data value to a stack that is already full will result in array overflow and lead to unpredictable behavior. |
| BM25 and vector | wrong | - | If a signal is being externally managed and reset, the application may miss events because the event state may no longer be equal to K_POLL_STATE_SIGNALED by the time the application checks. |
| AI Search hybrid | wrong | - | If the signal is being externally managed and reset via k_poll_signal_init(), it is possible that by the time the application checks, the event state may no longer be equal to K_POLL_STATE_SIGNALED, and a (naive) application will miss events. |

## W10: Where can the buzz pattern for a vibration motor come from?

Right source: docs/hardware/peripherals/haptics.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the model found no answer in the passages |
| Vector | right answer | 5 | The buzz pattern for a vibration motor can come from analog signals, preprogrammed (ROM) wavetables, synthesized (RAM) wavetables, and digital audio streams. |
| BM25 and vector | unsupported | - | The buzz pattern for a vibration motor can come from a PWM channel where the period sets the audio frequency and the duty cycle sets the perceived volume. |
| AI Search hybrid | unsupported | - | The buzz pattern for a vibration motor can come from a pwm-buzzer driven from a PWM channel, where the PWM channel period sets the audio frequency and the duty cycle sets the perceived volume. |

## W11: Why might the network code refuse to let its hardware go to sleep?

Right source: docs/services/pm/device.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | Suspending a device in the middle of a hardware transaction, like writing to flash memory, may lead to undefined behavior or inconsistent states. |
| Vector | missing | - | the quote is not in the passages |
| BM25 and vector | wrong | - | Suspending a device in the middle of a hardware transaction, like writing to flash memory, may lead to undefined behavior or inconsistent states. |
| AI Search hybrid | wrong | - | The network code might refuse to let its hardware go to sleep if it is in the middle of a hardware transaction, such as writing to a flash memory, which could lead to undefined behavior or inconsistent states. |

## W12: My clock chip misses a wake-up that is set too close to now. Which setting do I raise?

Right source: docs/kernel/services/timing/system_timer_drivers.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | right answer | 2 | Raise TIMER_CORE_ALARM_LEAD_CYCLES for hardware that has to carry the write into the counter's clock domain first and misses a match programmed closer than that. |
| AI Search hybrid | missing | - | the check found that the passage doesn't answer the question |

## W13: Is there a way to read several battery values in one go?

Right source: docs/hardware/peripherals/fuel_gauge.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 2 | Properties can be fetched in a batch using fuel_gauge_get_props. |
| Vector | wrong | - | Read and Decode allows the concurrent reading of many sensors with many channels in one thread. |
| BM25 and vector | right answer | 2 | Properties can be fetched in a batch using fuel_gauge_get_props. |
| AI Search hybrid | right answer | 1 | Properties can be fetched in a batch using fuel_gauge_get_props. |

## W14: How do I keep a check's strictness fixed no matter how the module is configured?

Right source: docs/kernel/services/other/assert.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 3 | To keep a check's strictness fixed, use ZASSERT_TERSE, ZASSERT_NORMAL or ZASSERT_VERBOSE (source 3). |
| Vector | right answer | 4 | To keep a check's strictness fixed, use ZASSERT_TERSE, ZASSERT_NORMAL or ZASSERT_VERBOSE source [4]. |
| BM25 and vector | right answer | 4 | To keep a check's strictness fixed, use ZASSERT_TERSE, ZASSERT_NORMAL or ZASSERT_VERBOSE source [4]. |
| AI Search hybrid | missing | 4 | the quote is not in the passages |

## W15: When I describe a small region of a permanent memory chip in the board file, what do the two numbers mean?

Right source: docs/services/storage/nvmem/index.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | The two numbers refer to the control area, which is reserved by producer and consumer queues, and the blocks area, which contains allocatable blocks carrying the content of the messages. |
| Vector | unsupported | - | The two numbers in reg = <0x0 0x100>; represent the start position and the total size of the region in bytes. |
| BM25 and vector | missing | - | the check found that the passage doesn't answer the question |
| AI Search hybrid | wrong | - | The two numbers in the board file describe the memory layout of the nrf52840dk board. |

## W16: After moving away from the old memory pools, why could my program suddenly run out of memory?

Right source: issues/31797.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | Moving away from the old pipe API, which is deprecated and will be removed in 4.3.0, might cause your program to run out of memory. |
| Vector | right answer | 5 | The replacement of using `k_heap` has a behavior difference that can result in applications that formerly allocated from mem_pools running out of memory with the replacement heap data structure. |
| BM25 and vector | right answer | 3 | The replacement of using `k_heap` has a behavior difference that can result in applications that formerly allocated from mem_pools running out of memory with the replacement heap data structure. |
| AI Search hybrid | right answer | 2 | The replacement of using `k_heap` has a behavior difference that can result in applications that formerly allocated from mem_pools running out of memory with the replacement heap data structure. |

## W17: The backend for talking to the other core never gives up the processor. What should its default urgency be?

Right source: issues/46170.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | right answer | 1 | The default urgency for the backend should be `K_PRIO_PREEMPT(0)` and the user can change it to a cooperative priority if needed using the `zephyr,priority` DT property. |
| BM25 and vector | right answer | 1 | The default urgency for the backend should be `K_PRIO_PREEMPT(0)` and the user can change it to a cooperative priority if needed using the `zephyr,priority` DT property. |
| AI Search hybrid | right answer | - | The backend for talking to the other core should have `K_PRIO_PREEMPT(0)` as the default value, allowing users to move to a cooperative priority if needed using the `zephyr,priority` DT property. |

## W18: Who creates the extra protected stack that each thread needs, me or the build?

Right source: docs/kernel/usermode/mpu_userspace.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 1 | The privileged stacks are created as part of the build process. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | right answer | 2 | The privileged stacks are created as part of the build process. |
| AI Search hybrid | right answer | 1 | The privileged stacks are created as part of the build process. |

## W19: What could replace the work item in the code path for incoming packets?

Right source: issues/34690.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 5 | A possible solution is to use `k_fifo` instead of `k_work` in the RX path, allowing `net_data_recv()` to place the `net_pkt` into a `k_fifo` rather than calling a workqueue handler. |
| Vector | right answer | 1 | A possible solution is to use `k_fifo` instead of `k_work` in the RX path, allowing `net_data_recv()` to place the `net_pkt` into a `k_fifo` instead of calling a workqueue handler. |
| BM25 and vector | right answer | 2 | A possible solution is to use `k_fifo` instead of `k_work` in the RX path, allowing `net_data_recv()` to place the `net_pkt` into a `k_fifo` instead of calling a workqueue handler. |
| AI Search hybrid | right answer | 2 | One possible solution could be to use `k_fifo` instead of `k_work` in RX path. |

## W20: How does the card controller know whether my buffer is to be filled or sent out?

Right source: docs/hardware/peripherals/sdhc.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 2 | The command opcode provided determines whether the buffer is used for sending or reading data. |
| Vector | wrong | - | The card controller knows whether a buffer is to be filled or sent out because there is a 32-bit message header with length, endpoint ID, and own block index at the beginning of the first block. |
| BM25 and vector | right answer | 5 | The command opcode provided determines whether the provided buffer is used for sending or reading data. |
| AI Search hybrid | right answer | 1 | The command opcode provided determines whether the provided buffer is used for sending or reading data. |

## W22: A sensor is the only thing hanging off a switched power line. Do I still need the voltage framework?

Right source: docs/hardware/peripherals/regulators.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right answer | 5 | If a sensor is the only thing hanging off a switched power line, you do not need the voltage framework and should use *-gpios devicetree properties instead. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | right answer | 5 | If a sensor is the only thing hanging off a switched power line, the regulator device infrastructure is not justified and *-gpios devicetree properties should be used. |
| AI Search hybrid | right answer | 4 | If a sensor is the only thing hanging off a switched power line, the regulator device infrastructure is not justified and *-gpios devicetree properties should be used. |

## W23: What does the virtual disk do when the pieces of my buffer are scattered over too many places in memory?

Right source: docs/services/storage/disk/virtio_blk.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | When blocks are allocated together, they may not be contiguous, which is useful for scatter-gather DMA transfers (source 5). |
| Vector | right answer | 1 | When a transfer is more fragmented than the segment budget allows, the driver splits it across several device requests. |
| BM25 and vector | right answer | 2 | When a transfer is more fragmented than the segment budget allows, the driver splits it across several device requests. |
| AI Search hybrid | right answer | 2 | When a transfer is more fragmented than the segment budget allows, the driver splits it across several device requests. |

## W24: Typing the command that lists network interfaces freezes my board. Where does it hang?

Right source: issues/36238.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | right answer | 2 | The board hangs in `iface_router_find_default` when the command `$ net iface` is typed. |
| BM25 and vector | right answer | 4 | The command hangs when it reaches the `k_mutex_lock` line in `net_if.c`. |
| AI Search hybrid | wrong | - | The command hangs because neither `printk` nor `NET_DBG` or similar commands were outputted to the console/shell. |

## W25: Which chip tells me what pull-up or pull-down is on the configuration pin of a reversible plug?

Right source: docs/hardware/peripherals/tcpc.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the check found that the passage doesn't answer the question |
| Vector | wrong | - | The vendor or SoC tells you what pull-up or pull-down is on the configuration pin of a reversible plug. |
| BM25 and vector | missing | - | the check found that the passage doesn't answer the question |
| AI Search hybrid | missing | - | the check found that the passage doesn't answer the question |

## W26: How many numbers do I write to pick a switch position along with the line, compared to the line alone?

Right source: docs/hardware/peripherals/mux.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | To pick a switch position, you write three numbers along with the line, compared to the line alone. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | wrong | - | Device D is given the number 0x00030609, which is four numbers to pick a switch position along with the line. |
| AI Search hybrid | missing | 3 | the check found that the passage doesn't answer the question |

## W27: How lopsided can the sorted tree get in the worst case?

Right source: docs/kernel/data_structures/rbtree.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | In the worst case, the sorted tree has runtimes on search and removal operations bounded at O(log2(N)) for a tree of size N [3]. |
| Vector | right answer | 4 | The path from the root of the tree to any leaf is no more than twice as long as the path to any other leaf. |
| BM25 and vector | right answer | 5 | The path from the root of the tree to any leaf is no more than twice as long as the path to any other leaf. |
| AI Search hybrid | right answer | 5 | The path from the root of the tree to any leaf is no more than twice as long as the path to any other leaf. |

## W28: How do I get an allocator that hands out chunks from an array that I placed myself?

Right source: docs/kernel/memory_management/sys_mem_blocks.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | You can assign a k_heap to draw allocations from for the target thread using the k_thread_heap_assign API. |
| Vector | missing | - | the quote is not in the passages |
| BM25 and vector | right answer | 5 | You can define an allocator using a pre-defined buffer by calling SYS_MEM_BLOCKS_DEFINE_WITH_EXT_BUF, providing the buffer and its alignment. |
| AI Search hybrid | missing | - | the model found no answer in the passages |

## W29: Is there a cheap way to tell if an element is already part of a chain?

Right source: docs/kernel/data_structures/dlist.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | failed | - | the model's answer can't be read |
| Vector | right answer | 1 | sys_dnode_is_linked will affirmatively return whether or not a node is currently linked into a dlist with zero overhead. |
| BM25 and vector | missing | 3 | the check found that the passage doesn't answer the question |
| AI Search hybrid | missing | - | the check found that the passage doesn't answer the question |

## W30: From what size on did the flash file system start failing after a few minutes?

Right source: issues/40453.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | The flash file system started failing after a few minutes when the block count was greater than the block size. |
| Vector | right answer | 3 | The flash file system started failing after the storage partition size was set to anything greater than 16MB, such as 32MB, resulting in failures after 5-15 minutes. |
| BM25 and vector | right answer | 3 | The flash file system started failing after a few minutes when the storage partition size was greater than 16MB. |
| AI Search hybrid | right answer | 1 | The flash file system started failing after a size greater than 16MB, such as 32MB. |

## W32: How can I queue something in first-come order without setting aside a word in it for the kernel?

Right source: docs/kernel/services/data_passing/fifos.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | A message queue can be used to queue something in first-come order, and it uses an arbitrary size with a power of two, and it can pend a thread or return -errno. |
| Vector | missing | - | the check found that the passage doesn't answer the question |
| BM25 and vector | wrong | - | Waiters are served in first-come-first-serve order, not in priority order. |
| AI Search hybrid | wrong | - | The waiters will be served in first-come-first-serve order, not in priority order. |

## W33: How do I leave out the low-power pin settings when that feature isn't compiled in, to save flash?

Right source: docs/hardware/pinctrl/index.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the quote is not in the passages |
| Vector | wrong | 1 | To save flash space when a firmware variant doesn't need power management, one should remove the sleep state from Devicetree. |
| BM25 and vector | wrong | 1 | To save flash space when a feature isn't compiled in, one should remove the sleep state from Devicetree if a firmware variant without power management configurations is needed. |
| AI Search hybrid | wrong | 1 | To save flash space when a feature isn't compiled in, one should remove the sleep state from Devicetree. |

## W34: The log area in flash is full. How do I make room for the next record?

Right source: docs/services/storage/fcb/fcb.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | wrong | - | You can either erase the oldest block of data to free up space or stop writing new data until existing data has been collected. |
| Vector | wrong | 2 | You can either erase the oldest block of data to free up some space or stop writing new data until existing data has been collected. |
| BM25 and vector | missing | 3 | the quote is not in the passages |
| AI Search hybrid | missing | 4 | the quote is not in the passages |

## W35: Which side of the motherboard's housekeeping bus can my program play?

Right source: docs/hardware/peripherals/smbus.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | 1 | the check found that the passage doesn't answer the question |
| Vector | right answer | 3 | Your program can play as a Controller, a Peripheral, or a Host on the System Management Bus (SMBus). |
| BM25 and vector | right answer | 1 | Your program can play as a Controller, a Peripheral, or a Host on the motherboard's housekeeping bus. |
| AI Search hybrid | right answer | 1 | Your program can play as a Controller, a Peripheral, or a Host on the motherboard's housekeeping bus. |

## W36: How much faster does the newer PC embedded-controller bus run than the one it replaces?

Right source: docs/hardware/peripherals/espi.md

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | missing | - | the model found no answer in the passages |
| Vector | right answer | 1 | The eSPI runs twice as fast (66MHz vs. 33MHz) than the interfaces it replaces. |
| BM25 and vector | right answer | 1 | The eSPI bus runs twice as fast, at 66MHz, compared to 33MHz of the bus it replaces. |
| AI Search hybrid | wrong | - | The 1-Wire bus reaches speeds of up to 15.4 kbps in standard mode and up to 125 kbps in overdrive mode. |

## W39: How do I show the picture from the camera on my phone?

Right source: none

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right refusal | - | the model found no answer in the passages |
| Vector | unsupported | - | Auxiliary displays do not support custom graphical output, so you cannot show pictures from the camera on your phone. |
| BM25 and vector | right refusal | - | the check found that the passage doesn't answer the question |
| AI Search hybrid | right refusal | - | the model found no answer in the passages |

## W43: How do I record the microphone to a sound file on the memory card?

Right source: none

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | unsupported | - | To read and write files and directories, you can use the file_system_api in include/zephyr/fs/fs.h, such as fs_open(), fs_read(), and fs_write. |
| Vector | right refusal | - | the check found that the passage doesn't answer the question |
| BM25 and vector | unsupported | - | To read and write files and directories, see the file_system_api in include/zephyr/fs/fs.h such as fs_open(), fs_read(), and fs_write(). |
| AI Search hybrid | unsupported | - | To record the microphone, first get the DMIC device, usually from devicetree, and then fill a dmic_cfg structure with I/O, channel, and stream settings, defining the memory buffer the DMIC uses to store received PCM data. |

## W44: Which chip should I buy for a product that must last ten years in the field?

Right source: none

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | unsupported | - | If the storage device can be written 20,000 times, it will last about 4,720,000 minutes, or approximately 9 years. |
| Vector | right refusal | - | the check found that the passage doesn't answer the question |
| BM25 and vector | right refusal | - | the check found that the passage doesn't answer the question |
| AI Search hybrid | right refusal | - | the check found that the passage doesn't answer the question |

## W45: How do I run a small neural network on the sensor readings?

Right source: none

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | unsupported | - | Fixed point DSP functions can be used for further processing of sensor data, such as low-pass filters, FFT, and fusion. |
| Vector | right refusal | - | the model found no answer in the passages |
| BM25 and vector | unsupported | - | This allows further processing using fixed point DSP functions that work on vectors of data, such as low-pass filters, FFT, and fusion. |
| AI Search hybrid | unsupported | - | This allows further processing using fixed point DSP functions that work on vectors of data, such as low-pass filters, FFT, and fusion. |

## W47: How do I back up the stored settings to a server on the internet?

Right source: none

| Mode | Outcome | Place | Answer or reason |
|---|---|---:|---|
| BM25 | right refusal | - | the model found no answer in the passages |
| Vector | right refusal | - | the model found no answer in the passages |
| BM25 and vector | unsupported | - | To back up stored settings to a server, you would use the settings_save() function, which utilizes an h_export implementation to store data. |
| AI Search hybrid | right refusal | - | the model found no answer in the passages |

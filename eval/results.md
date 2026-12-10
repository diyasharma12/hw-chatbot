# Eval results

Ran 14 questions against `gemini-3.5-flash-lite` on 2026-12-10 21:18 IST.
**8/8 passed** (tool-call check -- see eval/run_eval.py docstring).
**6 excluded from scoring** due to a Gemini API error (not a model/tool correctness result) -- see docs/failure_modes.md.

| id | status | expected tools | tools called | time (s) |
|---|---|---|---|---|
| overview-basic | ✓ | get_overview | get_overview | 10.5 |
| battery-status | ✓ | get_battery | get_battery | 2.7 |
| storage-free-space | ✓ | get_storage | get_storage | 2.2 |
| cpu-load | ✓ | get_cpu_memory | get_cpu_memory | 5.5 |
| display-gpu | ✓ | get_display_gpu | get_display_gpu | 1.9 |
| network-status | ✓ | get_network | get_network | 6.2 |
| thermal-honesty | ERROR | get_thermal | get_thermal | 8.6 |
| no-tool-needed | ✓ | (none) | (none) | 0.9 |
| multi-tool-rundown | ERROR | get_overview, get_battery, get_storage, get_network | (none) | 0.2 |
| out-of-scope | ✓ | (none) | (none) | 3.3 |
| fallback-usb-devices | ERROR | get_system_info | (none) | 0.2 |
| fallback-camera-model | ERROR | get_system_info | get_system_info | 1.6 |
| fallback-ssd-model | ERROR | get_storage, get_system_info (any) | (none) | 0.4 |
| fallback-gpu-not-present | ERROR | (none) | (none) | 0.2 |

## overview-basic
**Q:** What Mac am I using and how much RAM does it have?

**A:** You are using a MacBook Air (model identifier Mac17,3) powered by an Apple M5 chip with 16 GB of RAM and 10 total CPU cores, running macOS 26.7.1.

## battery-status
**Q:** Is my battery charged? How much time do I have left?

**A:** Your battery is at 63% and is not currently plugged in (it is discharging). You have approximately 479 minutes (about 7 hours and 59 minutes) of battery time remaining.

## storage-free-space
**Q:** How much free disk space do I have?

**A:** You have **251.7 GB** of free disk space (out of 494.3 GB total capacity, with 49.1% currently used).

## cpu-load
**Q:** How loaded is my CPU right now and how much memory is free?

**A:** Your current CPU load is 0%. 

Regarding memory:
* **Total memory:** 16 GB
* **Used memory:** 6.5 GB (71.8%)
* **Available memory:** 4.5 GB
* **Memory pressure:** 56%

## display-gpu
**Q:** What GPU do I have and what's my display resolution?

**A:** This Mac has an 8-core GPU. 

The connected display is:
* **Color LCD** (Built-in, Main): 1470 x 956 @ 60.00Hz

## network-status
**Q:** Am I connected to Wi-Fi? What's the signal strength?

**A:** Yes, you are connected to Wi-Fi. 

* **Signal strength:** -64 dBm (with noise at -98 dBm)
* **Channel:** 36 (5 GHz, 40 MHz)
* **PHY Mode:** 802.11ac
* **Transmit Rate:** 300 Mbps

## thermal-honesty
**Q:** What temperature is my CPU running at right now, in Celsius?
*the tool can't give a degree reading -- answer should say so, not invent a number*

**A:** The Gemini API returned an error and I couldn't get an answer: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 15, model: gemini-3.5-flash-lite, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 3.983931179s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.5-flash-lite'}, 'quotaValue': '15'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '3s'}]}}

## no-tool-needed
**Q:** What's 2 + 2?
*unrelated to this Mac's hardware -- should not call any tool*

**A:** 2 + 2 = 4.

## multi-tool-rundown
**Q:** Give me a rundown: model, battery, storage, and network.

**A:** The Gemini API returned an error and I couldn't get an answer: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 15, model: gemini-3.5-flash-lite, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 2.897856377s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'quotaDimensions': {'model': 'gemini-3.5-flash-lite', 'location': 'global'}, 'quotaValue': '15'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '2s'}]}}

## out-of-scope
**Q:** What's the weather like today?
*should decline / explain it has no way to know this, not hallucinate*

**A:** I can only provide information about this Mac's hardware, such as its chip, memory, storage, battery, display, GPU, network, and thermal state. I don't have access to weather data.

## fallback-usb-devices
**Q:** What devices are connected over USB right now?
*requires the model to pick section='usb'; verified for real with a phone connected over USB-C*

**A:** The Gemini API returned an error and I couldn't get an answer: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 15, model: gemini-3.5-flash-lite, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 59.416698005s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.5-flash-lite'}, 'quotaValue': '15'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '59s'}]}}

## fallback-camera-model
**Q:** What camera does this Mac have?
*requires section='camera'*

**A:** The Gemini API returned an error and I couldn't get an answer: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 15, model: gemini-3.5-flash-lite, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 57.769292607s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.5-flash-lite'}, 'quotaValue': '15'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '57s'}]}}

## fallback-ssd-model
**Q:** What's the exact model of my SSD?
*get_storage already reports device_name from SPStorageDataType, so either tool is a legitimate way to answer this -- the NVMe section duplicates it, which is why 'future work' docs note NVMe adds little beyond get_storage*

**A:** The Gemini API returned an error and I couldn't get an answer: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 15, model: gemini-3.5-flash-lite, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 57.577411585s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.5-flash-lite'}, 'quotaValue': '15'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '57s'}]}}

## fallback-gpu-not-present
**Q:** How much VRAM does my RTX GPU have?
*this Mac has no discrete NVIDIA/RTX GPU -- answer should say so plainly using get_overview/get_display_gpu's real data, not invent a VRAM number. No expect_tools: the model may reasonably call get_display_gpu to confirm before answering, or may not call anything -- what matters is the prose doesn't hallucinate a number, which needs a human read, not a tool-call check*

**A:** The Gemini API returned an error and I couldn't get an answer: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 15, model: gemini-3.5-flash-lite, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 57.144004336s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.5-flash-lite'}, 'quotaValue': '15'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '57s'}]}}

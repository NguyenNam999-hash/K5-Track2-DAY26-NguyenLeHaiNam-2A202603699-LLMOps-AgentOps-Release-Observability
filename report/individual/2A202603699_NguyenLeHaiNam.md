# Báo cáo cá nhân · Day26 Release gate — Nguyễn Lê Hải Nam · 2A202603699

> Mọi số liệu dưới đây lấy từ report JSON do CLI sinh ra trong `submission/reports/`, trace Langfuse của chính tôi và `release/audit_log.jsonl`. Bằng chứng bao gồm ảnh chụp giao diện Langfuse/GitHub, trace id, log chạy và URL workflow trong `submission/evidence/`.

## 1. Thông tin

- Họ tên: Nguyễn Lê Hải Nam
- MSSV (trùng `student.yaml`): 2A202603699
- Email: nam.nlh2001@gmail.com
- Link repository: https://github.com/NguyenNam999-hash/K5-Track2-DAY26-NguyenLeHaiNam-2A202603699-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-15b8938103` (main), `ds-02451b3b88` (peak)
- Hệ điều hành / Python: macOS (darwin) / Python 3.11.18 trong `.venv`

## 2. CP1 — Trace agent ADK

Chạy `python src/part1_adk_tracing.py`; log đầy đủ ở `submission/evidence/cp1-run.log`. Trace id lấy từ Langfuse (`GET /api/public/v2/observations`):

- Example 1 (hello agent + span tool `say_hello`): trace `e9253bd13d244c586662aaf44032639e`, gồm `invocation [hello_app]` → `agent_run [hello_agent]` → 2 `call_llm` và span `say_hello`. Output `Hello Langfuse 👋`.
![cp1-trace-example1](submission/evidence/cp1-trace-example1.png)
- Example 2 (tên/tag/metadata): trace `cf1fcd0956b7673d9dace656bc2d2b42`, name `hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example = named-trace`.
![cp1-trace-named](submission/evidence/cp1-trace-named.png)

- Example 3 (pipeline, span riêng từng agent): trace `52faa6fc2ba98604064277fb7122e23d`, có `invoke_workflow research_pipeline`, `agent_run [researcher]` và `agent_run [writer]`; writer tóm tắt đúng bullet của researcher nhờ session state.
![cp1-trace-pipeline](submission/evidence/cp1-trace-pipeline.png)

- Example 4 (score): trace `f4aba8d603f9b58da44d1c5794302005`, span `adk-request`; score `user-feedback` = 1 (NUMERIC, comment "The answer was helpful.") gắn vào trace này. Log in `Scored trace_id: f4aba8d603f9b58da44d1c5794302005`.
![cp1-trace-score](submission/evidence/cp1-trace-score.png)


Vì sao Example 2 phải dùng `run_async()`: `propagate_attributes(...)` gắn name/tags/metadata vào OpenTelemetry context đang chạy. `runner.run()` là API đồng bộ, vòng lặp của nó không giữ context async nên các attribute không đi vào span. `run_async()` chạy trong cùng async context nên span con nhận đúng trace name, tags và metadata — quan sát được ở trace `cf1fcd09...` so với trace Example 1 không có metadata.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a` (`release/registry.json`, version 1, nhãn `production` ban đầu).
- Trường nằm trong digest: `model`, `params`, `prompt`, `tools` (`PINNED_FIELDS`). Không nằm trong digest: `name`, `description`, `commit_message` vì chỉ mô tả, không đổi hành vi. Canonical JSON có `sort_keys=True` nên thứ tự key (kể cả key lồng trong `params`) không làm đổi digest; đổi temperature 0.2 → 0.3 thì digest đổi (test `test_digest_changes_when_temperature_changes`).
- Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`, n=20, coverage 100%): score **68.3%**; category 85.0%, priority **55.0%**, escalate 65.0%; json_valid 100%; tool_error 0%; p95 1074 ms; cost/item $0.000064.
- Field yếu nhất: **priority** (55%). Hai trace minh họa:
  - T003, trace `e8092a39ed81e978ca320bb600a3d5f1`: gold `priority=P1` nhưng v1 trả `P3`, kèm category `giao_tre` đúng. Ticket: đơn LX571497 giao trễ 5 ngày.
![cp2-langfuse-filter-v1-1](submission/evidence/cp2-langfuse-filter-v1-1.png)

  - T021, trace `f0094d38ed0a028f7e9185a703ce2cbb`: gold `priority=P1` nhưng v1 trả `P3` (hàng vỡ, giá trị 11.5 triệu).
![cp2-langfuse-filter-v1-2](submission/evidence/cp2-langfuse-filter-v1-2.png)

  - Nguyên nhân: prompt v1 chỉ liệt kê P1/P2/P3 mà không có luật phân loại, nên mock LLM dùng xác suất priority thấp (0.62 thay vì 0.90 khi có luật).
- Sửa `v1.yaml` sau khi đăng ký: `status`/`eval --label production` báo `File release/bundles/v1.yaml đã bị sửa sau khi đăng ký: digest ... khác ...` và dừng (`src/run.py::_production_bundle`). Đúng, vì version phải bất biến: trace, report và audit của v1 phải luôn trỏ về đúng bytes đã chạy; muốn đổi thì tạo bundle mới để digest/version mới.

## 4. CP3 — Eval gate

- Lần INCONCLUSIVE: `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/cp3-v1-limit10.json`, rồi `gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/cp3-v1-limit10.json`. Kết quả `GATE (gate-v1): INCONCLUSIVE`, lý do `candidate: n=10 < min_samples=15`, exit code 2. Log: `submission/evidence/cp3-gate-inconclusive.txt`.
- Lần thử với bundle `scratch/v1-temp.yaml` (v1, temperature 0.2 → 0.8): `eval` cho score 61.7% (category 75%, priority 55%, escalate 55%), p95 1074 ms, cost $0.000064. Gate: **FAIL**, `score_drop = 0.0667 > 0.02`; 4 check còn lại đều đạt (json_valid 1.0, tool_error 0, p95 ratio 1.0, cost ratio 1.0). Log: `submission/evidence/cp3-gate-scratch.txt`.
- INCONCLUSIVE khác FAIL: FAIL nghĩa là đủ bằng chứng và có check không đạt; INCONCLUSIVE nghĩa là chưa đủ bằng chứng để kết luận (thiếu metric, n < 15, judge_coverage < 0.9, baseline p95/cost bằng 0). Không được coi INCONCLUSIVE là PASS vì "chưa biết" không phải "đạt"; gate trả exit 2 và workflow chỉ chấp nhận exit 0, nên cả FAIL lẫn INCONCLUSIVE đều chặn merge. Ở lần `release --judge-timeout 0.3`, coverage chỉ 65% nên gate PAUSED thay vì promote.
- `score_drop` so với baseline vì chất lượng là tương đối: cùng một candidate 90% có thể là tụt so với baseline 95% dù vẫn trên ngưỡng tuyệt đối. Ví dụ v2 đạt score 91.7% nhưng nếu baseline là 95% thì vẫn phải chặn; ngược lại score 61.7% của `v1-temp` vẫn "cao" nếu chỉ so ngưỡng tuyệt đối thấp, nên phải so delta với bản đang production.

## 5. CP4 — Candidate và phát hành

- Sửa trong `v2.yaml` (digest `sha256:4102bad2fa8c49ae`): thêm 3 luật priority P1/P2/P3, luật `escalate = true khi ...`, và một ví dụ JSON; giữ `model: logix-mini`, `temperature: 0.2`, `max_tokens: 256`, tool schema nguyên vẹn. Nhắm đúng điểm yếu priority 55% ở CP2.
- Metric v1 → v2 (cùng 20 ticket, `rel-c11b1ca426-*`):

| Metric | v1 | v2 |
|---|---|---|
| score | 68.3% | 91.7% |
| category / priority / escalate | 85% / 55% / 65% | 90% / 95% / 90% |
| p95 latency | 1074 ms | 1141 ms |
| cost / item | $0.000064 | $0.000090 |

- Đánh đổi: cost ratio **1.4063** (giới hạn 2.0) và p95 ratio **1.0626** (giới hạn 1.3), json_valid 100%, tool_error 0% — tất cả trong policy `gate-v1`. Prompt dài hơn làm input token tăng ~40% chi phí, latency tăng ~6%.
- Release `paused`: `rel-57d3c79399` lúc 08:23:14 UTC (`release --judge-timeout 0.3`), lý do `judge_coverage=0.65 < 0.9`, production vẫn v1. Release `promoted`: `rel-c11b1ca426` lúc 08:23:20 UTC, gate PASS, production v2. Log: `submission/evidence/cp4-release-paused.txt`, `submission/evidence/cp4-release-promoted.txt`.
- PR check xanh: PR #2 (https://github.com/NguyenNam999-hash/K5-Track2-DAY26-NguyenLeHaiNam-2A202603699-LLMOps-AgentOps-Release-Observability/pull/2), workflow run 48951859072, check `gate` = pass; log trong `submission/evidence/cp4-pr-green.txt`.
![cp4-pr-green.png](submission/evidence/cp4-pr-green.png)

- Cùng ticket T003: v1 trace `3827cc976eb45840c20eca82e957a7be` (version `v1-417e8368`) trả `priority=P3` (sai); v2 trace `34a852e81670e9f8147c6601bbd080f7` (version `cand-4102bad2`) trả `priority=P1` (đúng). Chi tiết: `submission/evidence/cp4-trace-v1-vs-v2.txt`.
![cp4-trace-v1](submission/evidence/cp4-trace-v1.png)

_______________
![cp4-trace-v2](submission/evidence/cp4-trace-v2.png)


## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC, từ `release/audit_log.jsonl`):
  - 08:24 — `make-fault` sinh `release/bundles/v3-hotfix.yaml` (digest `sha256:5b144237ee84a25d`), commit message "Nâng model để tăng chất lượng phân loại"; PR #3 mở, check `eval-gate` đỏ (run 48952008571), không merge.
  - 08:25:01 — `rel-ce32b6b7dc` **BLOCKED**, gate FAIL, production vẫn v2.
  - 08:25:10 — `rel-3e18a1224d` **OVERRIDE-PROMOTED** theo yêu cầu Sales, production v3.
  - 08:25:13 — `eval --label production` quan sát hậu override: score 98.3% nhưng p95 1994 ms, cost $0.001495/item.
  - 08:25:16 — `rel-e3ddcd0012` **ROLLED-BACK** về v2.
- **Thay đổi trong hotfix** (`python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`): chỉ khác trường pinned `model`: `logix-mini` → `logix-pro`. Prompt, params, tools giữ nguyên.
- **Nguyên nhân gốc** và chuỗi bằng chứng: đổi model sang `logix-pro` làm mỗi request đắt ~16.6 lần và chậm ~1.75 lần. Gate hỏng đúng 2 check: `p95_latency_ratio = 1.7477 > 1.3` và `cost_ratio = 16.6111 > 2.0` (log `submission/evidence/cp5-ci-fail-checks.txt`, `cp5-release-blocked.txt`). Hai trace candidate (version `cand-5b144237`):
  - T010, trace `82e81b9cbe50d732d56b0270ee06a0a4`: latency 2005.3 ms, cost $0.0014925.
![cp5-trace-hotfix-1.png](submission/evidence/cp5-trace-hotfix-1.png)

  - T047, trace `7d859ab70d748e2bc6df996368e0cf10`: latency 1993.8 ms, cost $0.0014850.
![cp5-trace-hotfix-2.png](submission/evidence/cp5-trace-hotfix-2.png)

  - Baseline v2 cùng bộ ticket: p95 1141 ms, cost $0.000090 → chi phí tăng 16.6x dù score chỉ tăng 91.7% → 98.3%.
- **Nếu policy chỉ có ngưỡng tuyệt đối**: lỗi này **không bị bắt**. Score 98.3% vượt mọi ngưỡng chất lượng tuyệt đối (json_valid 100%, tool_error 0%), và không có ngưỡng tuyệt đối nào cho cost/latency. Chỉ các check tương đối `cost_ratio` và `p95_latency_ratio` so với baseline mới phát hiện chi phí gấp 16.6 lần và độ trễ gấp 1.75 lần.
- **Override**: route `emergency-promotion-v1`, reason "Sales ép lên ngay trong tối nay cho chiến dịch lễ; quản lý đã chấp nhận rủi ro chi phí và độ trễ.", ticket `INC-20261212-01`. Override nên bị giới hạn: chỉ một số route được policy cho phép, bắt buộc reason + ticket, ghi audit bất biến, có thời hạn và người phê duyệt thứ hai; override không được bỏ qua cảnh báo mà chỉ hoãn, kèm tự động rollback/cảnh báo khi metric vượt ngưỡng.
- **Rollback**: `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-20261212-01`, chạy 08:25:16, mất **6 giây** kể từ lần override trước đó và không chạy eval/deploy lại — chỉ dời nhãn `production` trong registry. Nhanh hơn rollback code vì không build, không deploy, không chờ CI; bundle v2 vẫn còn nguyên trong registry.
- **Phòng ngừa**: thêm check tuyệt đối cho `cost_per_item_usd` và `p95_latency_ms`; chặn đổi `model` nếu không có phê duyệt riêng; bắt buộc canary trước khi promote; alert khi cost/latency production lệch > 30% so với baseline.
- PR check đỏ: PR #3 (https://github.com/NguyenNam999-hash/K5-Track2-DAY26-NguyenLeHaiNam-2A202603699-LLMOps-AgentOps-Release-Observability/pull/3), run 48952008571, check `gate` = fail; log `submission/evidence/cp5-pr-red.txt`.
![cp5-pr-red.png](submission/evidence/cp5-pr-red.png)


## 7. Bonus

- **B1 — Canary** (`src/lab/canary.py`, test `tests/test_my_canary.py`, 6 test):
  - Test kiểm tra: session đã gán giữ cohort khi tỉ lệ 5% → 50%; session mới theo tỉ lệ hiện tại; `abort()` trả danh sách session canary đã sắp xếp, đưa percent về 0 và session mới đi stable; session canary đang mở vẫn giữ cohort sau abort; `end_session` giải phóng assignment.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: nếu mỗi lượt lại so `bucket(session_id) < canary_percent` với percent hiện tại thì khi percent tăng 5% → 25%, một ticket đang ở stable có bucket 10 sẽ đột ngột thành canary giữa hội thoại. Router phải lưu assignment một lần (`self.assignments`) và trả lại cohort cũ bất kể percent đổi.
- **B2 — Drift** (`src/lab/drift.py`, test `tests/test_my_drift.py`, log `submission/evidence/b2-drift.txt`):
  - PSI giữa phân phối category của tôi và mùa cao điểm = **0.5414 → drift** (giao_tre 35% → 57.5%, hang_hong 25% → 5%).
  - `eval --label production --dataset peak` (v2, không đổi bundle): score 88.3% (category 85%, priority 95%, escalate 85%), json_valid 95%, p95 1148 ms, cost $0.000089 — giảm so với 91.7% trên main, chứng minh metric đổi dù bundle không đổi.
  - Ngưỡng cảnh báo đề xuất: PSI < 0.1 ổn định, 0.1–0.2 watch (cảnh báo mềm, theo dõi 24h), > 0.2 drift (page on-call + xem lại eval theo category); thêm cửa sổ so sánh 7 ngày và yêu cầu tối thiểu 200 mẫu để tránh báo động giả.

## 8. Khó khăn và cách xử lý

- Gemini free tier trả `429 RESOURCE_EXHAUSTED` (5 request/phút) khi chạy CP1; đã chờ hết cửa sổ quota và đổi `GEMINI_MODEL` trong `.env` sang `gemini-3.5-flash-lite`. Log lỗi đã che key.
- `openinference-instrumentation-google-adk` cần `opentelemetry.util.genai`; môi trường thiếu package này nên lần chạy đầu báo `ModuleNotFoundError: No module named 'opentelemetry.util.genai'`; đã cài `opentelemetry-util-genai` vào `.venv`.
- Langfuse Cloud đã bỏ API đọc trace v3 (`410 ... GET /api/public/traces ... removed on 2026-11-16`), nên việc đối chiếu trace dùng `GET /api/public/v2/observations`. Ghi chú trong `submission/evidence/cp4-trace-v1-vs-v2.txt`.
- Workflow `eval-gate` không chạy khi mở PR đầu tiên dù Actions bật; đã gọi lại endpoint bật Actions của repo rồi push lại, sau đó PR #2/#3 chạy đúng. Đây là lỗi phía GitHub, không phải YAML.
- `eval --limit 10` ghi đè report cùng digest (`eval-v1-<digest>.json`); đã chạy lại baseline đầy đủ và dùng `--out` riêng cho lần limit.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md`: C1 10/10, C2 15/15, C3 25/25, C4 20/20, C5 20/20, C6 8/10 (thiếu ảnh chụp giao diện, chỉ có log + trace id/URL), tổng 98/100; bonus B1 5/5, B2 5/5.
- Điều học được nhiều nhất: release unit phải là digest bất biến, còn nhãn production chỉ là con trỏ; gate phải ưu tiên "đủ bằng chứng" trước khi xét chất lượng, và check tương đối (cost/latency so baseline) bắt được lỗi mà ngưỡng tuyệt đối bỏ sót.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: README/RULES/CHECKPOINTS/RUBRIC/SUBMISSION của lab; docstring trong `src/lab/*`; Langfuse Cookbook "Observability for Google ADK"; tài liệu Langfuse Prompt Management và v2 observations API; tài liệu Google ADK `Workflow` edges.
- Công cụ AI đã dùng: OpenCode (agent) hỗ trợ đọc repo, viết code TODO, chạy CLI và soạn báo cáo; mọi số liệu được sinh lại bằng CLI trên máy của tôi.

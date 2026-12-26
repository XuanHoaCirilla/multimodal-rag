# Handoff máy thứ hai: setup và chạy 5 môn

File này dành cho máy thứ hai. Mục tiêu là cài cùng môi trường với máy gốc, chạy phần môn được giao, rồi gửi kết quả về để gom. Chưa đánh giá trên máy này.

Ngày chốt phân công: 26/12/2026.  
Nhánh code lúc bàn giao: `develop`. Commit `ea6d317` là mốc trước khi đổi model. Máy thứ hai phải chạy bản code đã có `configs/models.yaml` với Gemini Embedding 2.  
Repo: `https://github.com/XuanHoaCirilla/multimodal-rag.git`

## 1. Phân công

| Máy | Môn | Việc |
|---|---|---|
| Máy gốc | IT001, IT002, IT003, IT004, IT005 | Chạy ingest, visual, caption và embedding bằng Gemini Embedding 2 cho 5 môn này. Vector cũ của IT002 và IT003 không dùng lại được. |
| Máy thứ hai | IT007, IT012, MA003, MA004, MA006 | Chạy ingest, visual, caption và embedding cho đúng 5 môn này. |

Hiện trạng lúc bàn giao trên máy gốc:

- Cả 10 môn đã có đơn vị chữ và transcript.
- IT002 và IT003 đã có ảnh trang, keyframe và vector của model cũ `qwen3-embedding-0.6b`. Vector đó thuộc chỉ mục khác, không dùng cho lần chạy Gemini.
- IT007, IT012, MA003, MA004 và MA006 chưa có `page_image` và `keyframe`.
- Ảnh rời của MA003, MA004 và MA006 chưa có caption.
- Máy thứ hai phải tự chạy lại 5 môn của mình trên chỉ mục mới. Không dùng `artifacts/index.sqlite` của máy gốc làm điểm bắt đầu.

Lần chạy này dùng [configs/models.yaml](../configs/models.yaml). Đây là cấu hình mặc định của mọi lệnh. Không truyền `configs/models.local.yaml`.

| Vai trò | Model | Chạy ở đâu |
|---|---|---|
| Embedding | google/gemini-embedding-2 | OpenRouter, cần `OPEN_ROUTER_API_KEY` |
| Rerank | qwen3-reranker-0.6b | Local, cổng 8091. Máy thứ hai không cần bật ở bước embedding. |
| Generator nhỏ / vừa / lớn | Qwen3.5-0.8B / Qwen3.5-2B / Qwen3.5-4B | Local. Máy thứ hai không sinh câu trả lời. |
| Judge | openai/gpt-5.4-nano | OpenRouter, cùng key với embedding. Chỉ máy đánh giá dùng. |
| Caption | Qwen3.5-4B | Local, cổng 8083 |
| Viết câu hỏi | Qwen3.5-4B | Local. Máy thứ hai không sinh câu hỏi. |
| Nhận dạng giọng nói | whisper-large-v3-turbo | Local MLX |

Hai máy phải dùng cùng file cấu hình này. Mã chỉ mục embedding được tính từ provider, tên model và tham số. Khác cấu hình thì vector không gom chung được. Vector Gemini có 1536 chiều và nhận cả chữ lẫn ảnh.

## 2. Những thứ Git không chứa

Các thư mục sau bị bỏ qua bởi `.gitignore`. Phải copy riêng sang máy thứ hai:

| Đường dẫn | Kích thước lúc bàn giao | Việc cần làm |
|---|---|---|
| `data/rag-uit-cntt/` | khoảng 19 GB | Bắt buộc copy đủ 10 thư mục môn và `_index/`. |
| `models/` | khoảng 7,8 GB | Copy, hoặc tải lại bằng lệnh ở mục 4. |
| `artifacts/` | máy gốc đang giữ chỉ mục demo | Không copy sang máy thứ hai. |
| `eval/runs/` | kết quả đánh giá máy gốc | Không cần cho phần việc của máy thứ hai. |
| `.env` | key API | Máy thứ hai cần `OPEN_ROUTER_API_KEY` trong `.env` ở thư mục gốc repo. Không gửi key trong file Markdown hay chat công khai. |

Cấu trúc dữ liệu phải giữ nguyên:

```text
data/rag-uit-cntt/
  IT007--he-dieu-hanh/
  IT012--to-chuc-va-cau-truc-may-tinh-ii/
  MA003--dai-so-tuyen-tinh/
  MA004--cau-truc-roi-rac/
  MA006--giai-tich/
  _index/
```

Máy thứ hai vẫn nên có đủ 10 môn trong `data/`, kể cả môn không chạy. Lệnh chỉ xử lý các môn được truyền bằng `--course`.

## 3. Máy cần có

Máy gốc là Mac Apple Silicon. Hướng dẫn này giả định máy thứ hai cũng là macOS Apple Silicon, vì model cục bộ đang dùng `llama-server` và MLX Whisper.

Cài các công cụ sau nếu máy chưa có:

```bash
brew install uv python@3.12 ffmpeg llama.cpp
```

Cài LibreOffice để có lệnh `soffice`, dùng khi chuyển DOCX và PPTX sang PDF. Kiểm tra:

```bash
uv --version
python3.12 --version
ffmpeg -version
llama-server --version
which soffice
```

`soffice` thường nằm ở `/opt/homebrew/bin/soffice` hoặc trong ứng dụng LibreOffice. Nếu `which soffice` không thấy, thêm thư mục chứa `soffice` vào `PATH` trước khi chạy ingest.

Dung lượng trống nên còn ít nhất 40 GB: dữ liệu khoảng 19 GB, model khoảng 8 GB, cộng ảnh trang, keyframe và chỉ mục.

## 4. Cài repo

```bash
git clone https://github.com/XuanHoaCirilla/multimodal-rag.git rag_elearning
cd rag_elearning
git checkout develop
git rev-parse HEAD
```

Commit phải mới hơn `ea6d317` và đã chứa bộ model trong `configs/models.yaml`: embedding `google/gemini-embedding-2` và judge `openai/gpt-5.4-nano` qua OpenRouter, generator Qwen3.5 local, reranker `qwen3-reranker-0.6b`. Nếu máy gốc gửi kèm thay đổi chưa có trên Git, dùng đúng bản code đó. Không chạy lại bằng commit cũ.

Copy `data/rag-uit-cntt/` vào repo. Sau đó cài thư viện:

```bash
uv sync
```

Nếu chưa copy `models/`, tải model. Có thể đặt `HF_TOKEN` nếu Hugging Face yêu cầu:

```bash
uv run rag local download
```

Lệnh này tải khoảng 8,4 GB vào `models/`, theo [configs/local-models.yaml](../configs/local-models.yaml).

Tạo `.env` ở thư mục gốc repo, không đặt trong `docs/`:

```bash
cp .env.example .env
```

Điền `OPEN_ROUTER_API_KEY`. Embedding và judge đều dùng key này.

Kiểm tra cấu hình và test:

```bash
uv run rag models show
uv run pytest -q
```

`rag models show` phải hiện `google/gemini-embedding-2`, `qwen3-reranker-0.6b`, Qwen3.5 0.8B/2B/4B và `openai/gpt-5.4-nano`. Cột API key của model local ghi `không cần`. Role embedding và judge phải ghi `có` trước khi chạy `embed`.

Không truyền `--models configs/models.local.yaml`. File đó là profile offline cũ, dùng embedding `qwen3-embedding-0.6b`. Nếu một máy dùng file đó, vector không gom được với máy kia.

## 5. Chạy 5 môn được giao

Mở Terminal tại thư mục repo. Giữ máy thức trong lúc chạy:

```bash
caffeinate -dims
```

Chạy lần lượt 4 lệnh dưới đây. Mỗi lệnh tự bỏ qua phần đã xong, nên nếu Wi-Fi hoặc máy bị ngắt thì chạy lại đúng lệnh đó. Không thêm `--force`.

```bash
COURSES=(--course IT007 --course IT012 --course MA003 --course MA004 --course MA006)

uv run rag ingest "${COURSES[@]}"
uv run rag visual "${COURSES[@]}"
uv run rag caption "${COURSES[@]}"
uv run rag embed "${COURSES[@]}"
```

`embed` là bước bắt buộc: đây là bước tạo vector tìm kiếm cho các đơn vị đã ingest, không được bỏ qua.

Thứ tự này bắt buộc:

1. `ingest` đọc PDF, Markdown, phụ đề VTT, ảnh và file Office. Video thiếu phụ đề được nhận dạng giọng nói.
2. `visual` render trang PDF và lấy keyframe từ MP4.
3. `caption` mô tả ảnh trang, keyframe và ảnh rời chưa có chữ. Bước này dùng model Qwen3.5-4B.
4. `embed` gọi `google/gemini-embedding-2` qua OpenRouter để tạo vector chữ và vector ảnh. Phải chạy sau `caption`, vì caption làm đổi nội dung đơn vị. Lệnh này cần mạng và `OPEN_ROUTER_API_KEY`. Nếu mất mạng, chạy lại cùng lệnh để tiếp tục từ lô đã lưu.

Theo dõi tiến độ ở một Terminal khác:

```bash
tail -f artifacts/progress.log
uv run rag status
uv run rag local status
```

`rag caption` tự bật server Qwen3.5-4B. `rag embed` gọi OpenRouter, không bật server embedding local. Không cần chạy `rag local serve` trước, trừ khi muốn kiểm tra server bằng `rag local status`.

Máy 16 GB không nạp đồng thời cả ba model chat. Các lệnh trên chỉ bật server cần cho từng bước. Không tự chạy thêm `chat-small`, `chat-medium` và `chat-large` cùng lúc.

Khi `ingest` kết thúc, lệnh có thể báo một số file lỗi và thoát với mã khác 0. Ghi lại danh sách file lỗi, rồi vẫn chạy tiếp `visual`, `caption` và `embed` cho các file đã đọc được.

## 6. Việc không chạy trên máy thứ hai

Không chạy các lệnh sau:

```bash
uv run rag eval
uv run rag qa generate
uv run rag demo
uv run rag ask "Ngăn xếp hoạt động theo nguyên tắc nào?"
```

Lý do: chỉ mục trên máy thứ hai chỉ có 5 môn. Truy vấn, sinh câu trả lời và đánh giá phải chạy trên kho đủ 10 môn. Nếu đánh giá trên 5 môn, kết quả sẽ khác lần chạy đủ 10 môn.

Cũng không chạy lại IT001 đến IT005 trên máy này.

## 7. Kiểm tra trước khi gửi kết quả

Chạy:

```bash
uv run rag status
```

`rag status` phải ghi `Index google/gemini-embedding-2`. Với 5 môn được giao, cần thấy:

- Các file đã ingest, trừ những file Office lỗi đã ghi lại.
- Cột `Còn phải embedding` bằng 0. Với Gemini, số này gồm cả đơn vị ảnh có file hình.
- Không còn ảnh chờ caption, hoặc chỉ còn ảnh caption lỗi đã ghi lại.

Lưu log:

```bash
uv run rag status > artifacts/status-may-thu-hai.txt
```

Dừng server trước khi copy file SQLite:

```bash
uv run rag local stop
```

Nếu còn tiến trình `rag`, dừng tiến trình đó. Chỉ copy `artifacts/index.sqlite` khi không còn lệnh nào đang ghi vào file này.

## 8. Gói gửi về máy gốc

Gửi các đường dẫn sau, giữ nguyên cấu trúc thư mục:

```text
artifacts/index.sqlite
artifacts/index.sqlite-wal
artifacts/index.sqlite-shm
artifacts/pages/
artifacts/frames/
artifacts/captions/
artifacts/asr/
artifacts/status-may-thu-hai.txt
artifacts/progress.log
```

`index.sqlite-wal` và `index.sqlite-shm` chỉ gửi nếu hai file này còn tồn tại sau khi đã dừng lệnh. Ưu tiên dừng sạch để SQLite ghi hết dữ liệu vào `index.sqlite`.

Không gửi `models/`, `.venv/` và `data/` nếu máy gốc đã có các thư mục đó.

Kèm theo một ghi chú ngắn:

- Commit code đã chạy.
- 5 môn đã chạy.
- Lệnh nào đã xong.
- File lỗi, nếu có.
- `rag status` cuối cùng.

## 9. Cách gom trên máy gốc

Máy gốc gom bằng lệnh `rag index merge`. Hai máy phải dùng cùng `configs/models.yaml`.

Điều kiện gom:

- Hai chỉ mục cùng `index_id` của `google/gemini-embedding-2`.
- Máy gốc đã embedding xong IT001, IT002, IT003, IT004 và IT005 bằng Gemini. Vector cũ của IT002 và IT003 không được tính.
- Gói gửi về nằm trong một thư mục, ví dụ `incoming/artifacts/`, gồm `index.sqlite` và các thư mục ảnh, caption, ASR.

Trên máy gốc, đặt gói nhận được tại `incoming/artifacts/`, rồi kiểm tra trước:

```bash
uv run rag index merge \
  --from incoming/artifacts \
  --course IT007 --course IT012 --course MA003 --course MA004 --course MA006 \
  --dry-run
```

Nếu bước kiểm tra không báo lỗi, gom thật:

```bash
uv run rag index merge \
  --from incoming/artifacts \
  --course IT007 --course IT012 --course MA003 --course MA004 --course MA006
```

Lệnh này sao lưu chỉ mục hiện tại vào `artifacts/backups/`, thay các môn được chọn bằng dữ liệu máy thứ hai, và chép ảnh, caption, ASR còn thiếu. Môn không được nêu trong `--course` được giữ nguyên.

Sau khi gom:

1. Chạy `uv run rag status` trên máy gốc. Cả 10 môn phải có vector Gemini.
2. Chỉ sau bước này mới sinh câu hỏi và chạy đánh giá. Judge `openai/gpt-5.4-nano` dùng cùng `OPEN_ROUTER_API_KEY`.
3. Lệnh đánh giá phải truyền đủ 10 môn:

```bash
uv run rag eval \
  --course IT001 --course IT002 --course IT003 --course IT004 --course IT005 \
  --course IT007 --course IT012 --course MA003 --course MA004 --course MA006 \
  --questions eval/data/qa_1100.jsonl \
  --name option-a-10-mon
```

File `eval/data/qa_1100.jsonl` chưa có ở thời điểm bàn giao. Không chạy lệnh đánh giá trên bộ 300 câu demo của IT002 và IT003 để thay cho lần chạy 10 môn.

Hai máy không được cùng ghi một file SQLite qua thư mục dùng chung.

## 10. Lỗi đã biết

Trên máy gốc, 14 file DOCX/PPTX từng lỗi khi chuyển bằng `soffice`. Trong đó, các file thuộc 5 môn của máy thứ hai là:

- `rag-uit-cntt/IT007--he-dieu-hanh/pptx/bht-cnpm/BHT CNPM Slide training/K20/Hệ điều hành/BHTCNPM_SlideLyThuyet_HeDieuHanh_GK1_2627.pptx`
- `rag-uit-cntt/IT012--to-chuc-va-cau-truc-may-tinh-ii/docx/bht-cnpm/BHT CNPM Đề thi thử GKI 2026-2027/K21/Tổ chức và cấu trúc máy tính/BHTCNPM_DeThiThu1_TC_CTMT2_GK1_2627.docx`
- `rag-uit-cntt/IT012--to-chuc-va-cau-truc-may-tinh-ii/docx/bht-cnpm/BHT CNPM Đề thi thử GKI 2026-2027/K21/Tổ chức và cấu trúc máy tính/BHTCNPM_DeThiThu2_TC_CTMT2_GK1_2627.docx`
- `rag-uit-cntt/IT012--to-chuc-va-cau-truc-may-tinh-ii/pptx/bht-cnpm/BHT CNPM Đáp án GKI 2026-2027/K21/TCCTMT2/Đáp án _IT012_Đề 2_TCVCTMT .pptx`
- `rag-uit-cntt/MA003--dai-so-tuyen-tinh/docx/bht-cnpm/BHT CNPM Đề thi thử GKI 2026-2027/K21/Đại số tuyến tính/BHTCNPM_DeThiThu2_DSTT_2627_GK1.docx`
- `rag-uit-cntt/MA003--dai-so-tuyen-tinh/khac/on-tap/dai-so-tuyen-tinh-study-with-me.docx`
- `rag-uit-cntt/MA003--dai-so-tuyen-tinh/pptx/chuong-02-05-on-tap/ĐẠI_SỐ_TUYẾN_TÍNH_C2_5_CK1_TRAINING.pptx`
- `rag-uit-cntt/MA003--dai-so-tuyen-tinh/pptx/chuong-03-04/ĐSTT_Chương_3___4.pptx`
- `rag-uit-cntt/MA006--giai-tich/docx/bht-cnpm/BHT CNPM Đề thi thử GKI 2026-2027/K21/Giải tích/BHTCNPM_DeThiThu1_GT_GK1_2627.docx`
- `rag-uit-cntt/MA006--giai-tich/khac/tich-phan-suy-rong/tich-phan-suy-rong.docx`
- `rag-uit-cntt/MA006--giai-tich/pptx/on-tap-cuoi-ky/Training_Templated-Shared.pptx`

Nếu máy thứ hai chuyển được các file này, ghi lại là đã xử lý được. Nếu vẫn lỗi, gửi nguyên đường dẫn và thông báo lỗi.

Các điểm khác cần biết:

- `ingest` trả mã lỗi nếu còn file lỗi, nhưng các file đã xong vẫn được lưu.
- Chạy lại cùng lệnh sẽ bỏ qua file và ảnh đã xong.
- Caption keyframe của 5 môn có thể mất nhiều giờ. Giữ máy thức bằng `caffeinate`.
- Server cục bộ chỉ lắng nghe trên chính máy đó. Không dùng server của máy gốc từ máy thứ hai.

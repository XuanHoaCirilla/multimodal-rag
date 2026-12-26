# Chạy mới từ đầu đến embedding

File này dành để copy từng khối lệnh, chạy tuần tự trên một máy. Lần chạy này đọc lại toàn bộ học liệu, tạo lại ảnh trang, keyframe, caption và vector. Không dùng chỉ mục, caption hay vector cũ.

Phạm vi: cả 10 môn. Dừng sau `embed`. Chưa chạy hỏi đáp hay đánh giá.

Model lấy từ `configs/models.yaml`:

| Bước | Model |
|---|---|
| Nhận dạng video thiếu phụ đề | whisper-large-v3-turbo, local |
| Caption ảnh | Qwen3.5-4B, local |
| Embedding | `google/gemini-embedding-2` qua OpenRouter |

Không truyền `--models configs/models.local.yaml`.

## 0. Mở Terminal tại repo

```bash
cd "/Users/tommynguyen/Desktop/Đại học UIT/19_DoAn/rag_elearning"
```

Giữ máy thức trong suốt lần chạy. Để cửa sổ này mở:

```bash
caffeinate -dims
```

Mở thêm một Terminal khác để theo dõi:

```bash
cd "/Users/tommynguyen/Desktop/Đại học UIT/19_DoAn/rag_elearning"
tail -f artifacts/progress.log
```

## 1. Cài công cụ

```bash
brew install uv python@3.12 ffmpeg llama.cpp
brew install --cask libreoffice
uv sync
```

Kiểm tra. Mọi lệnh phải in được phiên bản, và `soffice --version` phải chạy được:

```bash
uv --version
python3.12 --version
ffmpeg -version
ffprobe -version
llama-server --version
which soffice
soffice --version
```

Nếu `soffice --version` báo không tìm thấy `/Applications/LibreOffice.app/Contents/MacOS/soffice`, cài lại LibreOffice rồi kiểm tra lại. Chưa chạy ingest khi `soffice` còn lỗi.

Dữ liệu phải có đủ 10 thư mục môn và `_index/`:

```bash
ls "data/rag-uit-cntt"
```

Cần thấy:

```text
IT001--nhap-mon-lap-trinh
IT002--lap-trinh-huong-doi-tuong
IT003--cau-truc-du-lieu-va-giai-thuat
IT004--co-so-du-lieu
IT005--nhap-mon-mang-may-tinh
IT007--he-dieu-hanh
IT012--to-chuc-va-cau-truc-may-tinh-ii
MA003--dai-so-tuyen-tinh
MA004--cau-truc-roi-rac
MA006--giai-tich
_index
```

## 2. Key và model

`.env` ở thư mục gốc repo phải có `OPEN_ROUTER_API_KEY`.

```bash
uv run rag models show
```

Role `embedding` phải ghi `có`. Các role local ghi `không cần`.

Tải model local dùng cho caption và nhận dạng giọng nói. Lệnh này bỏ qua file đã có:

```bash
uv run rag local download
```

Cần có các file:

```bash
ls models/ggml-org/Qwen3.5-4B-GGUF
ls models/mlx-community/whisper-large-v3-turbo
```

`Qwen3.5-4B-GGUF` phải có cả file model và file `mmproj`.

## 3. Xóa kết quả cũ, giữ học liệu

Khối này dừng server local, rồi chuyển chỉ mục, ảnh trang, keyframe, caption, ASR và PDF chuyển từ Office sang một thư mục lưu. `data/`, `models/` và `.env` được giữ nguyên.

```bash
uv run rag local stop

STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p "artifacts-cu-$STAMP"
for name in index.sqlite index.sqlite-wal index.sqlite-shm pages frames captions asr converted progress.log; do
  if [ -e "artifacts/$name" ]; then
    mv "artifacts/$name" "artifacts-cu-$STAMP/"
  fi
done
mkdir -p artifacts
ls "artifacts-cu-$STAMP"
```

Sau bước này, `artifacts/` không còn `index.sqlite`. Lần chạy sau sẽ tạo chỉ mục mới.

## 4. Danh sách 10 môn

Dán khối này một lần trong Terminal đang chạy:

```bash
COURSES=(
  --course IT001 --course IT002 --course IT003 --course IT004 --course IT005
  --course IT007 --course IT012 --course MA003 --course MA004 --course MA006
)
```

## 5. Ingest

Đọc PDF, Markdown, ảnh, phụ đề `.vi.vtt`, DOCX, PPTX. Video không có `.vi.vtt` được nhận dạng giọng nói.

```bash
uv run rag ingest "${COURSES[@]}" --force --asr
```

Lệnh phải kết thúc với `lỗi 0`. Nếu còn lỗi Office, sửa `soffice` rồi chạy lại đúng lệnh ingest ở trên. Chưa sang bước visual khi ingest còn lỗi.

Kiểm tra:

```bash
uv run rag status
```

Cần thấy:

- File lỗi = 0
- Cả 10 môn đều có đơn vị
- PDF scan được đánh dấu đã đọc, dù một số trang chưa có chữ

Năm PDF scan hiện không có lớp chữ. Ingest vẫn nhận file, nhưng chữ của chúng chỉ xuất hiện sau `visual` và `caption`.

## 6. Visual

Render từng trang PDF thành ảnh và lấy keyframe từ mọi MP4. Bước này tạo đơn vị hình cho trang ít chữ và video.

```bash
uv run rag visual "${COURSES[@]}" --force
```

Lệnh phải kết thúc với lỗi 0. Nếu một video lỗi, chạy lại cùng lệnh. File đã xong sẽ được làm lại vì có `--force`.

Kiểm tra ảnh đã tạo:

```bash
find artifacts/pages -type f | wc -l
find artifacts/frames -type f | wc -l
```

Cả hai số phải lớn hơn 0.

## 7. Caption

Mô tả ảnh rời chưa có chữ, keyframe, và trang ảnh có dưới 40 ký tự. Phải chạy sau `visual`, trước `embed`.

```bash
uv run rag caption "${COURSES[@]}"
```

Lệnh tự bật server Qwen3.5-4B. Máy 16 GB chỉ nên chạy caption, không mở thêm model chat khác.

Lệnh phải kết thúc với `lỗi 0`. Ảnh lỗi vẫn còn trong danh sách chờ caption. Chạy lại cùng lệnh để thử lại ảnh chưa có file `artifacts/captions/*.done`.

Kiểm tra:

```bash
uv run rag status
```

`Ảnh chờ caption` phải bằng 0.

## 8. Embedding

Nhúng chữ và ảnh bằng `google/gemini-embedding-2`. Cần mạng và `OPEN_ROUTER_API_KEY`. `--force` xóa vector của chỉ mục Gemini hiện tại rồi nhúng lại từ đầu.

```bash
uv run rag embed "${COURSES[@]}" --force
```

Nếu mất mạng hoặc bị ngắt, chạy lại lệnh sau, không thêm `--force`, để tiếp tục từ lô đã lưu:

```bash
uv run rag embed "${COURSES[@]}"
```

## 9. Kiểm tra đã xong embedding

```bash
uv run rag status
uv run rag local stop
```

`rag status` phải ghi `Index google/gemini-embedding-2`.

Cần thấy:

- File lỗi = 0
- Ảnh chờ caption = 0
- Còn phải embedding = 0
- Đã embedding bằng Đơn vị cần nhúng

Theo dõi log nếu cần đối chiếu:

```bash
tail -n 50 artifacts/progress.log
```

## Thứ tự không được đảo

1. Cài công cụ và sửa `soffice`
2. Xóa kết quả cũ
3. `ingest`
4. `visual`
5. `caption`
6. `embed`

`visual` phải xong trước `caption`, vì caption đọc ảnh trang và keyframe. `caption` phải xong trước `embed`, vì caption làm đổi nội dung đơn vị.

Không dùng `uv run rag index run` cho lần chạy này. Lệnh đó chỉ ingest rồi embedding, bỏ qua `visual` và `caption`.

## Nếu bị ngắt giữa chừng

Chạy lại đúng lệnh của bước đang dở. Không xóa `artifacts/` lần nữa, trừ khi muốn bắt đầu lại từ mục 3.

| Bước bị ngắt | Lệnh chạy lại |
|---|---|
| Ingest | `uv run rag ingest "${COURSES[@]}" --asr` |
| Visual | `uv run rag visual "${COURSES[@]}"` |
| Caption | `uv run rag caption "${COURSES[@]}"` |
| Embedding | `uv run rag embed "${COURSES[@]}"` |

Các lệnh chạy lại ở bảng này không có `--force`, nên phần đã xong được bỏ qua.

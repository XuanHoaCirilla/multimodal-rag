# Option A: ưu tiên chất lượng

Cập nhật model sau thực nghiệm ban đầu, ngày 26/12/2026. Bộ đang chạy nằm ở `configs/models.yaml` và được mọi bước pipeline dùng:

- Embedding: `google/gemini-embedding-2` qua OpenRouter
- Reranker: `qwen3-reranker-0.6b`
- Generator nhỏ / vừa / lớn: Qwen3.5-0.8B / Qwen3.5-2B / Qwen3.5-4B, chạy local
- LLM judge: `openai/gpt-5.4-nano` qua OpenRouter
- Caption, viết câu hỏi và nhận dạng giọng nói vẫn dùng Qwen3.5-4B local và whisper-large-v3-turbo local

Phần mô tả model API bên dưới là kế hoạch ban đầu. Khi hai chỗ khác nhau, lấy bộ model ở trên.

Hệ thống RAG đa phương thức cho 10+ môn UIT, viết bằng Python + LangChain/LangGraph. Đánh giá trên 1.100 câu (1.000 trong phạm vi + 100 ngoài phạm vi), gồm hai phần:

- Phần truy vấn: 4 cấu hình, đánh giá theo top-K.
- Phần LLM trả lời: đánh giá bằng LLM judge trên lưới đầy đủ 4 cấu hình truy vấn × 3 model sinh (12 tổ hợp).

Chi phí ước tính thô cả đồ án: **115–150 USD**.

## Yêu cầu đề án (đã chốt)

- Kho dữ liệu càng lớn càng tốt: ít nhất 10 môn, nạp mọi loại file có sẵn. Thêm môn mới chỉ cần thả thư mục vào rồi chạy ingest.
- Bộ đánh giá 1.100 câu:
  - 1.000 câu trong phạm vi = 10 môn × 5 nhóm × 20 câu.
  - 100 câu ngoài phạm vi = 5 nhóm × 20 câu; hệ thống phải trả lời là câu hỏi không liên quan.
  - 5 nhóm: văn bản/PDF, slide, video, hình ảnh, đa nguồn.
- So sánh cách truy vấn: tìm kiếm keyword truyền thống (BM25), RAG chỉ dùng dense, và hybrid của hệ thống (thêm biến thể có rerank).
- So sánh 3 cỡ model sinh câu trả lời: nhỏ (dưới 8B), vừa (~30B), lớn (~100B).
- So sánh mọi cấu hình truy vấn với mọi model sinh (lưới đầy đủ).
- Một LLM judge bên thứ 3, ổn định, chấm hai thứ: top-K truy xuất và câu trả lời. Judge không trả lời câu hỏi; câu trả lời luôn do hệ thống sinh.
- Ưu tiên chất lượng đa ngôn ngữ (Việt + Anh) hơn giá.

## Model đã chọn (kiểm tra 18/12/2026)

- **Embedding văn bản + thị giác: `gemini-embedding-2`** (GA, cập nhật 04/2026). Text, ảnh trang, slide và keyframe nằm chung một không gian vector.
  - Tiếng Việt tốt nhất trong các API. Benchmark cộng đồng 12/2026 (native / QA): gemini-embedding-2 75,9 / 88,0; Cohere embed-5-pro 72,8 / 84,7; voyage-4-lite 69,1 / 84,5.
  - Dẫn đầu truy xuất tài liệu dạng ảnh đa ngôn ngữ: Miracl-Vision 76,1, so với Voyage Multimodal 3.5 71,8 và Qwen3-VL-Embedding-8B 63,8.
  - Gần đầu khi truy vấn chéo ngôn ngữ (Việt hỏi, tài liệu Anh): 57,7, so với voyage-4-large 58,8.
  - Giá $0,20/1M token văn bản, khoảng $0,00012/ảnh; Batch API giảm 50%. Mỗi request tối đa 8.192 token và 6 ảnh.
- **Rerank: `Qwen/Qwen3-Reranker-8B` qua DeepInfra** ($0,05/1M token, 32k context, có trường `instruction`).
  - Họ Qwen3-Reranker đứng đầu benchmark rerank tiếng Việt (bản 4B đạt 69,1 MAP, bge-reranker-v2-m3 đạt 63,6). Mạnh về code (MTEB-Code 81,2), hợp với các môn IT.
  - Đơn vị thị giác được rerank qua caption + OCR.
  - Không dùng `qwen3-vl-rerank` vì chỉ có ở vùng Bắc Kinh. Dự phòng trong config: `qwen3-rerank` (Alibaba Singapore), Voyage `rerank-3`.
- **Sinh câu trả lời: họ Qwen3.5** (đa phương thức gốc, 201 ngôn ngữ, Apache 2.0). Cùng một họ để chỉ có kích thước thay đổi:
  - Nhỏ: `Qwen3.5-4B` (DeepInfra, $0,03 / $0,15 cho mỗi 1M token vào/ra).
  - Vừa: `Qwen3.5-27B`, dense (DeepInfra, $0,26 / $2,60). Là model mặc định của bản demo.
  - Lớn: `Qwen3.5-122B-A10B`, MoE 10B active (OpenRouter qua Alibaba, $0,26 / $2,08).
  - Cả ba: tắt thinking, temperature 0, cùng prompt, cùng ngữ cảnh.
- **LLM judge: `gpt-6.1-terra`** (OpenAI, phát hành 10/2026; đọc được ảnh; structured outputs; giá flex $0,50 / $2,50).
  - Khác họ với model sinh câu trả lời (Qwen) và model viết câu hỏi (Gemini), tránh việc judge ưu ái câu trả lời cùng họ.
  - Không chọn GPT-5-mini (ngừng hoạt động 11/12/2026) hay Gemini 3.6 Flash (chặn project mới từ 19/11/2026, ngừng 28/01/2027).
  - Ghim tên model trong config, reasoning effort thấp, output JSON theo schema.
- **Viết bộ câu hỏi: `gemini-3.8-flash`** (GA, duy trì đến ít nhất 09/2027, đọc được ảnh slide và keyframe). Giá tăng gấp đôi từ 01/01/2027, nên chạy xong trước 31/12.
- **OCR và mô tả ảnh: `gemini-3.1-flash-lite`** (GA, duy trì đến ít nhất 05/2027; $0,25 / $1,50; Batch giảm 50%).
- **Nhận dạng giọng nói: Groq `whisper-large-v3-turbo`** ($0,04/giờ), chỉ cho video thiếu phụ đề.
- **Chi phí ước tính thô:** xem mục "Chi phí ước tính thô" bên dưới.

```yaml
# configs/models.yaml
embedding:  {provider: google, model: gemini-embedding-2, dim: 1536}
reranker:   {provider: deepinfra, model: Qwen/Qwen3-Reranker-8B, top_n: 8}
generators:
  small:  {provider: deepinfra,  model: Qwen/Qwen3.5-4B}
  medium: {provider: deepinfra,  model: Qwen/Qwen3.5-27B}       # mặc định
  large:  {provider: openrouter, model: qwen/qwen3.5-122b-a10b} # kiểm tra slug khi tạo key
judge:      {provider: openai, model: gpt-6.1-terra, reasoning_effort: low, tier: flex}
qa_writer:  {provider: google, model: gemini-3.8-flash}
captioner:  {provider: google, model: gemini-3.1-flash-lite, batch: true}
asr:        {provider: groq, model: whisper-large-v3-turbo}
```

## Kiến trúc tổng thể

```mermaid
flowchart LR
  subgraph offline [Offline ingest]
    rawDocs["PDF, DOCX, PPTX, MD"] --> pdfParse["PyMuPDF: text + ảnh trang"]
    rawVideo["MP4 + vi.vtt"] --> vttParse["Khử lặp VTT + cửa sổ thời gian"]
    rawVideo --> frames["ffmpeg keyframe + pHash"]
    rawImg["PNG, JPG, HEIC"] --> imgNorm["Chuẩn hóa ảnh"]
    pdfParse --> caption["gemini-3.1-flash-lite: OCR + mô tả"]
    frames --> caption
    imgNorm --> caption
    pdfParse --> units["KnowledgeUnit + locator"]
    vttParse --> units
    caption --> units
    units -->|"gemini-embedding-2"| textIdx[("Chroma text")]
    units -->|"gemini-embedding-2"| visIdx[("Chroma visual")]
    units --> bm25Idx[("bm25s Việt + Anh")]
  end
  subgraph online [Online QA]
    webUI["Next.js"] --> api["FastAPI + LangGraph"]
    api --> rewrite["Viết lại truy vấn, chỉ khi chạy thật"]
    rewrite --> bm25R["R1 BM25"]
    rewrite --> denseR["R2 Dense"]
    rewrite --> visR["Visual"]
    bm25R --> rrf["R3 RRF"]
    denseR --> rrf
    visR --> rrf
    rrf --> rerank["R4 Qwen3-Reranker-8B"]
    rerank --> gate{"Điểm rerank vượt ngưỡng?"}
    gate -->|"có"| gen["Qwen3.5 sinh câu trả lời + trích dẫn"]
    gate -->|"không"| refuse["Câu từ chối mẫu"]
    gen --> webUI
    refuse --> webUI
  end
  subgraph evalLoop [Đánh giá]
    qaSet["1.100 câu: gemini-3.8-flash"] --> runner["Lưới 4 cấu hình truy vấn x 3 model sinh"]
    runner --> judge["Judge gpt-6.1-terra"]
    judge --> report["Chỉ số + bootstrap + kiểm định judge"]
  end
  textIdx -.-> denseR
  bm25Idx -.-> bm25R
  visIdx -.-> visR
```

## Dữ liệu: kho lớn và mở rộng được

- Nạp toàn bộ 10 môn trong [data/rag-uit-cntt](../data/rag-uit-cntt): khoảng 7.700 trang PDF, 274 giờ video, 144 ảnh. Gồm cả giáo trình tiếng Anh, đề thi thử và đáp án, sổ tay, slide.
- Bù video còn thiếu bằng [data/rag-uit-cntt/_index/tai-video-con-thieu.sh](../data/rag-uit-cntt/_index/tai-video-con-thieu.sh). Script cần cookie YouTube nên hai bạn tự chạy.
- Thêm môn mới: tạo `data/rag-uit-cntt/<MÃ>--<slug>/` theo cấu trúc hiện có (`pdf/`, `pptx/`, `docx/`, `video/`, `image/`, `khac/`). Ingest chỉ xử lý file mới hoặc đã đổi nội dung (so theo hash).
- Thống kê kho cho báo cáo: số file theo loại, số trang, giờ video, số đơn vị theo modality, tổng token.
- Để chạy nhanh khi kho lớn: BM25 dùng `bm25s` (ma trận thưa), bọc thành retriever LangChain riêng. `rank_bm25` chậm khi vượt vài trăm nghìn đơn vị.

## Cấu trúc repo

```
rag_elearning/
  data/                          # học liệu, chỉ đọc
  docs/                          # plan, ghi chú
  configs/models.yaml            # Option A: role -> provider + model
  configs/models.option-b.yaml   # Option B, cùng cấu trúc
  configs/experiments/grid.yaml  # lưới 4 cấu hình truy vấn x 3 model sinh (tham chiếu theo tên role)
  src/rag/
    core/        config.py, cache.py (SQLite), ratelimit.py, schema.py
    models/      base.py (interface), registry.py, hub.py (ModelHub), cached.py, langchain.py
    providers/   openai_compat.py, gemini.py, rerankers.py, fake.py  (chia theo giao thức API, không theo model)
    cli.py       rag models show | rag models check
    ingest/      catalog.py, pdf.py, office.py, markdown.py, vtt.py, frames.py, images.py, caption.py, chunk.py
    index/       chroma_store.py, bm25s_store.py, build.py
    retrieve/    retrievers.py (R1-R4), rerank.py, refusal.py, query_rewrite.py
    generate/    prompts.py, graph.py (LangGraph), citations.py
    api/         main.py (FastAPI)
  eval/
    qa_generate.py, qa_filter.py, qa_spotcheck/      # bộ 1.100 câu
    run_grid.py                                      # phần 1 + phần 2, chạy song song, có checkpoint
    judge_retrieval.py, judge_answer.py, rubrics/    # LLM judge
    metrics.py, bootstrap.py, judge_agreement.py
  web/                           # Next.js
  artifacts/                     # units.parquet, pages/, frames/, chroma/, bm25s/, cache.sqlite (gitignore)
```

Python hệ thống là 3.15, quá mới với nhiều thư viện ML, nên dùng `uv` với Python 3.12 (`/opt/homebrew/bin/python3.12` có sẵn). ffmpeg, `soffice`, Node 22 và pnpm đã cài.

### Đổi model không cần sửa code

- Mọi khâu lấy model qua `ModelHub` theo tên role: `hub.embedder()`, `hub.reranker()`, `hub.chat("generator")`, `hub.chat("judge")`, `hub.chat("captioner")`, `hub.transcriber()`. Code pipeline không chứa tên model hay tên nhà cung cấp.
- Role trỏ tới một provider + model trong `configs/models.yaml`. Provider khai báo `kind` (giao thức API), base URL và tên biến môi trường chứa key.
- Implementation chọn theo cặp (capability, kind):
  - Chat và ASR: mọi endpoint tương thích OpenAI (OpenAI, OpenRouter, DeepInfra, Groq, endpoint OpenAI của Gemini).
  - Embedding: Gemini native.
  - Rerank: DeepInfra, hoặc kiểu Cohere/Jina/Voyage (`rerank_api`).
  - Fake: chạy offline khi test.
  - Thêm nhà cung cấp mới chỉ cần thêm một class có `@register`.
- Ba cách đổi model:
  - Sửa một dòng YAML.
  - Ghi đè tạm thời: `uv run rag models show --set roles.judge.model=...`.
  - Đổi cả bộ cấu hình: `RAG_MODELS_FILE=configs/models.option-b.yaml`.
- Alias (`generator -> generators.medium`) đổi model mặc định của bản demo mà không sửa code gọi.
- Cache key gồm provider + model + params, nên đổi model sẽ tự gọi lại API thay vì dùng kết quả cũ.
- `uv run rag models check` gọi thử từng role để xác nhận key, slug và tham số trước khi chạy pipeline thật.

## Đơn vị tri thức

```python
class KnowledgeUnit(BaseModel):
    unit_id: str                 # sha1(course|path|locator|modality)
    course_code: str             # "IT003"
    lesson: str | None           # lấy từ tên thư mục: "buoi-05-ham", "chuong-04-ham"
    source_path: str             # tương đối so với data/
    doc_kind: Literal["document", "slide", "video", "image", "handbook"]  # khớp 5 nhóm câu hỏi
    modality: Literal["text", "table", "page_image", "transcript", "keyframe", "image"]
    page: int | None = None      # trang PDF hoặc số slide
    t_start: float | None = None
    t_end: float | None = None
    lang: Literal["vi", "en"]
    text: str                    # nội dung chunk, transcript, hoặc OCR + mô tả
    image_path: str | None = None
    video_url: str | None = None
```

## Luồng offline

- PDF: PyMuPDF lấy text theo trang và render ảnh trang.
  - Phân loại `slide` hay `document` theo tỷ lệ khung trang (ngang 16:9 hoặc 4:3) và mật độ chữ.
  - Trang không có lớp chữ, hoặc chữ lỗi font VNI/TCVN3: OCR bằng `gemini-3.1-flash-lite`.
  - Chia chunk khoảng 500 token, chồng lấn 80 token, không cắt qua ranh giới trang.
- DOCX/PPTX: chuyển sang PDF bằng `soffice --headless --convert-to pdf`, rồi đi chung pipeline PDF.
- Bỏ qua: `*.vi-orig.vtt` (giống hệt `.vi.vtt`), `*.en.vtt`, `*.info.json`, `.DS_Store`.
- VTT: chỉ lấy dòng có thẻ `<c>` (phần chữ mới của mỗi cue) kèm mốc thời gian, rồi cắt cửa sổ 60–90 giây (chồng lấn 15 giây) tại ranh giới câu.
- Keyframe: ffmpeg lấy 1 khung mỗi 4 giây, loại khung gần trùng bằng pHash (khoảng cách Hamming ≤ 6), gắn với đoạn transcript cùng thời điểm.
- Mô tả/OCR: gửi keyframe, ảnh rời và trang ít chữ qua Batch API của `gemini-3.1-flash-lite`. Kết quả JSON gồm `ocr_text`, `description`, `has_diagram`.
- Embedding: gửi theo lô bằng Batch API, cache theo `sha256(content + model)`. Đơn vị thị giác nhúng dạng `[ảnh, caption]`.

## Luồng online

- Truy xuất song song ba nhánh, mỗi nhánh lấy top 30, hợp nhất bằng RRF không trọng số (`EnsembleRetriever` của `langchain_classic`, `c=60`, `id_key="unit_id"`). Rerank bằng một compressor tự viết gọi DeepInfra:

```python
resp = httpx.post(f"https://api.deepinfra.com/v1/inference/{RERANK_MODEL}",
                  headers=auth, json={"queries": [query], "documents": texts,
                                      "instruction": RERANK_INSTRUCTION})
scores = resp.json()["scores"]
```

- Từ chối câu ngoài phạm vi qua hai lớp:
  - Điểm rerank cao nhất dưới ngưỡng τ (hiệu chỉnh trên tập dev) thì trả câu từ chối mẫu cố định.
  - Prompt yêu cầu model trả đúng câu mẫu đó khi ngữ cảnh không đủ.
  - Câu mẫu cố định giúp phát hiện từ chối bằng luật; judge chỉ xử lý các ca mơ hồ.
- Sinh câu trả lời: văn bản kèm tối đa 4 ảnh, trích dẫn dạng `[n]`, hậu kiểm loại bỏ trích dẫn không có trong ngữ cảnh. Stream qua SSE; lịch sử hội thoại lưu bằng checkpointer SQLite của LangGraph.
- Viết lại truy vấn (khôi phục dấu, thêm bản dịch tiếng Anh) chỉ bật khi chạy thật. Thí nghiệm truy xuất dùng nguyên câu hỏi gốc cho mọi cấu hình.

## Bộ câu hỏi đánh giá (1.100 câu)

- Câu ngoài phạm vi (100): viết theo phong cách từng nhóm, ví dụ hỏi về một slide hay một đoạn video không có trong kho. Trộn câu hoàn toàn ngoài lề với câu gần chủ đề nhưng kho không có.
- Chia tập phân tầng theo môn × nhóm: 10% dev (chỉnh prompt và ngưỡng τ), 90% test (chỉ dùng để báo cáo).
- Quy trình sinh:
  1. Lấy mẫu đơn vị hạt giống theo môn × nhóm. Nhóm đa nguồn ghép 2–3 đơn vị khác modality cùng chủ đề, tìm bằng độ tương đồng embedding.
  2. `gemini-3.8-flash` viết câu hỏi, đáp án tham chiếu, `gold_unit_ids` và độ khó. Nhóm slide/hình ảnh được gửi kèm ảnh; nhóm video được gửi kèm transcript. Sinh dư khoảng 1,5 lần để còn lọc.
  3. Lọc tự động: bỏ câu trùng (cosine > 0,9), bỏ câu chép nguyên văn tài liệu (ROUGE-L cao), và dùng judge xác nhận câu hỏi trả lời được từ gold với đáp án đúng.
  4. Câu ngoài phạm vi chỉ được giữ khi top-20 truy xuất không có đơn vị nào trả lời được (judge xác nhận).
  5. Kiểm tay ngẫu nhiên 10% (~110 câu) và báo cáo tỷ lệ chấp nhận. Không duyệt tay toàn bộ.

## Thiết kế thí nghiệm đánh giá

Đánh giá tách làm hai phần: **phần truy vấn** và **phần LLM trả lời**. Cả hai dùng cùng bộ 1.100 câu, và mọi cấu hình truy vấn đều được ghép với mọi model sinh.

Bốn cấu hình truy vấn, dùng chung cho cả hai phần:

- R1 Keyword: BM25 trên văn bản + caption/OCR (tìm kiếm truyền thống).
- R2 RAG chỉ dense: `gemini-embedding-2` trên collection text.
- R3 Hybrid: dense text + BM25 + visual, hợp nhất RRF.
- R4 Hybrid + rerank (hệ thống đầy đủ): R3 rồi `Qwen3-Reranker-8B`.

Mọi cấu hình dùng nguyên câu hỏi gốc, không viết lại truy vấn.

### Phần 1: đánh giá truy vấn (4 cấu hình, top-K)

- Chạy 4 cấu hình trên 1.000 câu trong phạm vi; mỗi cấu hình trả về top-10. Kết quả truy vấn không phụ thuộc model sinh, nên phần này chỉ có 4 lượt chạy.
- LLM judge (`gpt-6.1-terra`) chấm độ liên quan của từng kết quả trong top-10:
  - Gộp mọi cặp (câu hỏi, đơn vị) xuất hiện trong top-10 của 4 cấu hình, bỏ trùng, và chấm mỗi cặp đúng một lần (kiểu pooling của TREC). Mỗi lần gọi chấm tối đa 10 đơn vị, thứ tự xáo trộn; đơn vị thị giác gửi kèm ảnh.
  - Thang điểm: 0 không liên quan, 1 liên quan một phần, 2 chứa câu trả lời.
- Chỉ số tại K = 1, 5, 10: Precision@K, Hit Rate@K, nDCG@K, MRR, và Recall@K tính trên tập liên quan đã gộp.
- Mốc khách quan: Hit@K và Recall@K theo `gold_unit_ids` của bộ câu hỏi.
- 100 câu ngoài phạm vi không có kết quả đúng nên không tính chỉ số truy vấn. Chúng được dùng để hiệu chỉnh ngưỡng từ chối τ (trên tập dev) và được đo ở phần 2.
- Phân tích theo nhóm câu hỏi (văn bản/PDF, slide, video, hình ảnh, đa nguồn), môn và độ khó.

### Phần 2: đánh giá LLM trả lời (mọi cấu hình × mọi model, bằng LLM judge)

- Lưới đầy đủ: 4 cấu hình truy vấn × 3 model sinh (`Qwen3.5-4B`, `Qwen3.5-27B`, `Qwen3.5-122B-A10B`) = 12 tổ hợp × 1.100 câu = 13.200 câu trả lời.
- Kết quả truy vấn của mỗi cấu hình được cache từ phần 1 và dùng chung cho cả 3 model, nên mọi model nhận đúng cùng một ngữ cảnh.
- LLM judge (`gpt-6.1-terra`) chấm từng câu trả lời. Judge thấy câu hỏi, đáp án tham chiếu, ngữ cảnh đã truy xuất và câu trả lời, không thấy tên tổ hợp:

```python
class AnswerVerdict(BaseModel):
    correctness: int          # 1-5, đúng đắn so với đáp án tham chiếu và bằng chứng
    faithfulness: int         # 1-5, không khẳng định gì ngoài ngữ cảnh
    completeness: int         # 1-5
    practicality: int         # 1-5, tính thực tiễn: dễ hiểu, có ví dụ/hướng dẫn hữu ích cho sinh viên
    citation_precision: float # tỷ lệ trích dẫn thực sự hỗ trợ nhận định
    refused: bool
    refusal_correct: bool     # câu ngoài phạm vi: từ chối đúng; câu trong phạm vi: không từ chối nhầm
    verdict: Literal["pass", "fail"]
    rationale: str
```

- Chỉ số cho từng tổ hợp: tỷ lệ đạt, điểm trung bình từng tiêu chí, độ chính xác trích dẫn. Với 100 câu ngoài phạm vi: tỷ lệ từ chối đúng. Với 1.000 câu trong phạm vi: tỷ lệ từ chối nhầm.
- Phân tích từ lưới:
  - Hiệu ứng của cách truy vấn khi giữ cố định model, và hiệu ứng của cỡ model khi giữ cố định cách truy vấn.
  - Tương tác giữa hai yếu tố: truy vấn tốt hơn giúp model nhỏ nhiều hơn hay ít hơn model lớn.
  - Theo nhóm câu hỏi, môn và độ khó.

### Độ tin cậy của judge, thống kê và tái lập

- Kiểm định judge: hai bạn gán nhãn tay khoảng 150 cặp truy xuất (phần 1) và 100 câu trả lời (phần 2), lấy mẫu phân tầng theo cấu hình và tổ hợp (khoảng 3–4 giờ). Báo cáo accuracy và Cohen's kappa giữa judge và người, kèm hướng lệch (judge khắt khe hơn hay dễ dãi hơn).
- Thống kê: bootstrap ghép cặp 10.000 lần, khoảng tin cậy 95% cho hiệu số giữa các cấu hình (phần 1) và giữa các tổ hợp (phần 2).
- Tái lập: cache mọi lần gọi API, ghi model id và ngày chạy, lưu kết quả thô vào `eval/runs/<timestamp>/`. Chạy song song theo giới hạn tốc độ của từng nhà cung cấp, có checkpoint theo (tổ hợp, câu hỏi) để chạy tiếp được khi bị ngắt.

## Giao diện (Next.js)

- Chat dạng stream; trích dẫn là chip có thể bấm.
- Trình xem nguồn: PDF.js mở đúng `#page=N`; video HTML5 đặt `currentTime=t_start`, có link YouTube `?t=` dự phòng.
- Trang tìm kiếm và quản lý tài liệu theo môn; tải file lên thì ingest riêng file đó.

## Lộ trình (18/12 đến 18/01)

- 18–20/12: repo, config, wrapper các nhà cung cấp, cache, catalog; smoke test truy xuất tiếng Việt với 20 câu.
- 20–23/12: ingest toàn bộ, batch mô tả ảnh, lập chỉ mục.
- 22–27/12: sinh và lọc bộ 1.100 câu (phải xong trước 31/12); R1–R4; sinh câu trả lời; FastAPI.
- 27–30/12: phần 1 (4 cấu hình truy vấn, judge chấm top-K) và phần 2 (12 tổ hợp, judge chấm câu trả lời).
- 30/12–04/01: Next.js; kiểm định judge bằng nhãn tay; thống kê; phân tích lỗi.
- 04–18/01: viết báo cáo và demo.

## Chi phí ước tính thô

Đơn giá cho một lượt chạy 1.100 câu, giả định mỗi câu khoảng 5.000 token ngữ cảnh (8 đoạn + 1–2 ảnh), câu trả lời khoảng 400 token, và khoảng 90 ứng viên được rerank:

| Hạng mục | Mỗi lượt |
|---|---|
| Sinh câu trả lời: 4B / 27B / 122B-A10B | ~0,25 / 2,6 / 2,4 USD |
| Judge `gpt-6.1-terra` chấm câu trả lời | ~4,3 USD |
| Judge `gpt-6.1-terra` chấm top-10 (mỗi cấu hình truy vấn) | ~3,7 USD |
| Rerank `Qwen3-Reranker-8B` | ~2,1 USD |

Tổng:

- Một lần cho cả đồ án: embedding ~5 USD, mô tả ảnh ~15 USD (khoảng 35.000 ảnh, Batch), viết bộ câu hỏi ~7 USD.
- Phần 1: rerank ~2 USD; judge chấm top-10 cho 4 cấu hình ~15 USD.
- Phần 2: sinh 13.200 câu trả lời ~21 USD; judge chấm 13.200 câu trả lời ~52 USD.
- Cộng khoảng 117 USD; thêm dự phòng 30%: **khoảng 115–150 USD**.

## Thay đổi so với đề cương (cần ghi trong báo cáo)

- Model Qwen3 chạy local (0.6B–2B) thay bằng model qua API: `gemini-embedding-2`, `Qwen3-Reranker-8B` và ba cỡ Qwen3.5.
- Phạm vi 3 môn / 400 câu mở rộng thành 10+ môn / 1.100 câu, gồm 100 câu ngoài phạm vi.
- Đánh giá tách hai phần: truy vấn (4 cấu hình, top-K) và LLM trả lời (lưới 4 cấu hình × 3 model sinh).
- RAGAs thay bằng LLM judge với rubric riêng (RAGAs bản chất cũng dùng LLM chấm). Nếu còn thời gian có thể chạy thêm Faithfulness của RAGAs để đối chiếu.

## Rủi ro và cách xử lý

- Model API ngừng hoạt động giữa chừng (đã xảy ra với GPT-5-mini): mọi model nằm trong config; `lifecycle.py` kiểm tra trạng thái trước khi chạy thí nghiệm chính; cache toàn bộ output.
- Judge thường khắt khe hơn người: đo bằng mẫu nhãn tay và báo cáo cả hai hướng lỗi.
- Câu hỏi do LLM sinh dễ trùng từ với tài liệu, làm lợi cho BM25: lọc bằng ROUGE-L và yêu cầu diễn đạt lại.
- PDF tiếng Việt lỗi font hoặc bản scan: OCR bằng Gemini. Video 480p làm OCR chữ nhỏ kém: bù bằng transcript và ảnh trang PDF tương ứng.
- Video thiếu dữ liệu: IT001 buổi 09 có mp4 nhưng không có vtt, chạy Groq Whisper. IT001 buổi 10 không có cả hai, bù bằng script tải video.

## Danh sách việc

- [x] Dựng repo bằng uv + Python 3.12, cấu trúc src/rag + eval, configs/models.yaml, .env, cache SQLite
- [x] Lớp model đổi được qua config (ModelHub + registry), wrapper Gemini / DeepInfra / OpenRouter / OpenAI / Groq, cache, giới hạn tốc độ, `rag models show|check`
- [ ] Điền `.env`, chạy `rag models check` cho mọi role; smoke test truy xuất 20 câu tiếng Việt
- [ ] Bù video thiếu bằng `_index/tai-video-con-thieu.sh`, quy trình thêm môn mới, script thống kê kho dữ liệu
- [ ] Catalog + PDF (PyMuPDF, OCR dự phòng, phân loại tài liệu/slide), DOCX/PPTX qua soffice, Markdown, tạo KnowledgeUnit
- [ ] Khử lặp VTT + cắt cửa sổ thời gian, keyframe ffmpeg + pHash, Whisper cho video thiếu phụ đề
- [ ] `gemini-3.1-flash-lite` Batch: OCR + mô tả cho keyframe, ảnh rời, trang ít chữ
- [ ] `gemini-embedding-2` vào Chroma text/visual + bm25s (Việt + Anh); nạp tăng dần theo hash file
- [ ] R1 BM25, R2 dense, R3 hybrid RRF, R4 hybrid + Qwen3-Reranker-8B; ngưỡng từ chối τ
- [ ] LangGraph sinh câu trả lời có trích dẫn với 3 cỡ Qwen3.5, hậu kiểm trích dẫn, câu từ chối mẫu
- [ ] FastAPI: /chat (SSE), /search, /source, /files, /courses
- [ ] Sinh 1.100 câu bằng `gemini-3.8-flash`, lọc tự động, kiểm tay 10%; xong trước 31/12
- [ ] `run_grid.py`: phần 1 (4 cấu hình truy vấn) và phần 2 (12 tổ hợp × 1.100 câu), chạy song song có checkpoint
- [ ] Judge `gpt-6.1-terra`: phần 1 chấm top-K có pooling, phần 2 chấm 13.200 câu trả lời theo rubric; bootstrap 10.000 lần
- [ ] Gán nhãn tay khoảng 150 cặp truy xuất + 100 câu trả lời, tính accuracy và Cohen's kappa của judge
- [ ] Next.js: chat stream, chip trích dẫn, trình xem PDF/slide/video, tìm kiếm, quản lý tài liệu
- [ ] Bảng kết quả phần 1 theo cấu hình × K, phần 2 theo tổ hợp; phân tích theo nhóm / môn / độ khó, tương tác truy vấn × model, phân tích lỗi; ghi phần thay đổi so với đề cương

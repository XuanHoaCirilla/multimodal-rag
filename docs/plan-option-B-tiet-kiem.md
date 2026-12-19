# Option B: tiết kiệm, giữ kiến trúc và hiệu năng

Hệ thống RAG đa phương thức cho 10+ môn UIT, viết bằng Python + LangChain/LangGraph, mọi model chạy qua API. Kiến trúc và pipeline giống hệt [Option A](plan-option-A-chat-luong.md). Khác biệt: dùng model rẻ hơn ở những khâu chất lượng ngang hoặc giảm rất ít. Đánh giá trên 1.100 câu, gồm hai phần:

- Phần truy vấn: 4 cấu hình, đánh giá theo top-K.
- Phần LLM trả lời: đánh giá bằng LLM judge trên lưới đầy đủ 4 cấu hình truy vấn × 4 model sinh (16 tổ hợp).

Chi phí ước tính thô: **45–60 USD** (đã gồm dự phòng 30%). Trường hợp xấu nhất xem mục 16.

## 1. Phạm vi và yêu cầu đề án

- Kho dữ liệu càng lớn càng tốt: ít nhất 10 môn, nạp mọi loại file có sẵn (khoảng 7.700 trang PDF, 274 giờ video, 144 ảnh). Thêm môn mới chỉ cần thả thư mục vào rồi chạy ingest.
- Bộ đánh giá 1.100 câu:
  - 1.000 câu trong phạm vi = 10 môn × 5 nhóm × 20 câu.
  - 100 câu ngoài phạm vi = 5 nhóm × 20 câu; hệ thống phải từ chối.
  - 5 nhóm: văn bản/PDF, slide, video, hình ảnh, đa nguồn.
- So sánh 4 cách truy vấn: BM25 (keyword truyền thống), RAG chỉ dense, hybrid, hybrid + rerank.
- So sánh model sinh câu trả lời theo 3 cỡ: nhỏ (dưới 8B), vừa (~30B, 2 model), lớn (~100B).
- So sánh mọi cấu hình truy vấn với mọi model sinh (lưới đầy đủ).
- Một LLM judge bên thứ 3, ổn định, chấm top-K truy xuất và chấm câu trả lời. Câu trả lời luôn do hệ thống sinh.

## 2. Model

| Khâu | Model | Giá (mỗi 1M token, vào / ra) |
|---|---|---|
| Embedding văn bản + ảnh | `gemini-embedding-2` | $0,20 văn bản, ~$0,00012/ảnh; Batch giảm 50% |
| Rerank | `Qwen3-Reranker-4B` (DeepInfra) | $0,025 |
| Sinh câu trả lời, nhỏ | `Qwen3.5-4B` (DeepInfra) | $0,03 / $0,15 |
| Sinh câu trả lời, vừa (mặc định) | `Qwen3.5-35B-A3B` MoE (DeepInfra) | $0,14 / $1,00 |
| Sinh câu trả lời, vừa (so sánh) | `Qwen3.5-27B` dense (DeepInfra) | $0,26 / $2,60 |
| Sinh câu trả lời, lớn | `Qwen3.5-122B-A10B` MoE (OpenRouter) | $0,26 / $2,08 |
| OCR + mô tả ảnh | Ling 3.0 Flash VL (DeepInfra); dự phòng Qwen3.8 Flash, rồi `gemini-3.1-flash-lite` | $0,06 / $0,18 |
| Viết bộ câu hỏi | `gemini-3.8-flash` qua Batch API | $0,375 / $1,875 (đến 31/12) |
| LLM judge | `gpt-oss-120b` (DeepInfra) | $0,037 / $0,17 |
| Judge đối chiếu / dự phòng | `gpt-6.1-terra` flex (OpenAI) | $0,50 / $2,50 |
| Nhận dạng giọng nói | Groq `whisper-large-v3-turbo` | $0,04/giờ |

```yaml
# configs/models.yaml
embedding:  {provider: google, model: gemini-embedding-2, dim: 1536}
reranker:   {provider: deepinfra, model: Qwen/Qwen3-Reranker-4B, top_n: 8}
generators:
  small:     {provider: deepinfra,  model: Qwen/Qwen3.5-4B}
  medium:    {provider: deepinfra,  model: Qwen/Qwen3.5-35B-A3B}   # mặc định
  medium_d:  {provider: deepinfra,  model: Qwen/Qwen3.5-27B}
  large:     {provider: openrouter, model: qwen/qwen3.5-122b-a10b} # kiểm tra slug khi tạo key
judge:          {provider: deepinfra, model: openai/gpt-oss-120b, reasoning_effort: low}
judge_ref:      {provider: openai, model: gpt-6.1-terra, tier: flex}   # đối chiếu trên mẫu nhãn tay; dự phòng nếu kappa < 0,6
qa_writer:  {provider: google, model: gemini-3.8-flash, batch: true}
captioner:          {provider: deepinfra, model: inclusionAI/Ling-3.0-Flash-VL}  # kiểm tra slug; chỉ dùng nếu đạt bài thử tiếng Việt
captioner_fallback: {provider: google, model: gemini-3.1-flash-lite, batch: true}
asr:        {provider: groq, model: whisper-large-v3-turbo}
```

```yaml
# configs/experiments/grid.yaml
retrieval: [R1_bm25, R2_dense, R3_hybrid, R4_hybrid_rerank]
generators: [small, medium, medium_d, large]
questions: eval/data/qa_1100.jsonl
judge: judge
```

Mọi lần gọi model chỉ đọc model từ file config. Đổi model, thêm tổ hợp hay quay về Option A đều chỉ cần sửa config.

## 3. Vì sao model rẻ hơn vẫn giữ chất lượng

Các khâu chia làm hai loại:

- Ảnh hưởng hiệu năng hệ thống (người dùng thấy): embedding, rerank, model sinh mặc định, OCR/mô tả ảnh. Chỉ đổi khi có bằng chứng chất lượng giảm rất ít. Với model sinh tier vừa, lưới 16 tổ hợp đo trực tiếp chênh lệch giữa 35B-A3B và 27B trên toàn bộ tập test.
- Chỉ ảnh hưởng đánh giá: LLM judge. Judge rẻ hơn không làm hệ thống kém đi; độ tin cậy của phép đo được kiểm soát bằng bước kiểm định judge với nhãn tay.

### Judge: `gpt-oss-120b` (judge của Option A: `gpt-6.1-terra`)

- Nghiên cứu của Elastic so 30 judge với nhãn người (09/2026). Độ chính xác cân bằng: Claude Opus 4.7 69,3%, GLM-5.2 69,2%, Gemini 3.6 Flash 67,7%, GPT-OSS 120B 66,8%. Chi phí mỗi lần chấm $0,00046, so với $0,0036 của Gemini 3.6 Flash.
- Rẻ hơn `gpt-6.1-terra` khoảng 14 lần mỗi lượt chấm. Với lưới 16 tổ hợp, chi phí chấm câu trả lời là khoảng 5 USD, so với khoảng 70 USD.
- Trọng số mở (Apache 2.0) nên không bị nhà cung cấp ngừng như GPT-5-mini (ngừng 11/12/2026). Có nhiều nơi host: DeepInfra, Groq (JSON schema strict), Fireworks.
- Khác họ với model sinh (Qwen) và model viết câu hỏi (Gemini), tránh việc judge ưu ái câu trả lời cùng họ.
- Hạn chế:
  - Chỉ đọc văn bản, nên đơn vị thị giác được chấm qua caption + OCR.
  - Đa ngôn ngữ yếu hơn: MMMLU 78,2, so với 85,9 của Qwen3.5-27B.

### OCR + mô tả ảnh: Ling 3.0 Flash VL (Option A: `gemini-3.1-flash-lite`)

- Phép thử độc lập (10/2026, 200 ảnh từ OCRBench và tài liệu):
  - `gemini-3.1-flash-lite`: 93,1%, $0,86 / 1.000 ảnh.
  - `gemini-3.5-flash-lite`: 91,0%, $0,87.
  - Qwen3.8 Flash: 90,7%, $0,47.
  - Ling 3.0 Flash VL: 90,5%, $0,11.
  - GLM 5.3 Flash: 90,3%, $0,55.
  - Tác giả coi năm model này ngang nhau vì cách biệt nằm trong sai số của 200 ảnh.
- Rủi ro: ảnh thử chủ yếu là tiếng Anh, chưa có số liệu cho dấu tiếng Việt. Vì vậy Ling chỉ được dùng nếu qua bài thử tiếng Việt (mục 13).
- Model mô tả ảnh không phải một trục của lưới: nó chỉ ảnh hưởng đơn vị thị giác, và bài thử 50 ảnh đủ để chọn.

### Model sinh tier vừa: `Qwen3.5-35B-A3B` mặc định, `Qwen3.5-27B` để so sánh (Option A: chỉ 27B)

- Theo bảng benchmark của Qwen:
  - MMMLU 85,2 so với 85,9.
  - MMLU-ProX 81,0 so với 82,2.
  - Chỉ số đa ngôn ngữ của Artificial Analysis 86 so với 87.
- `Qwen3.5-35B-A3B` nhanh hơn rõ: độ trễ p50 0,91 giây so với 3,58 giây, tốc độ 82 so với 45 token/giây (OpenRouter, 12/2026).
- Điểm yếu: IFEval 91,9 so với 95,0, tức tuân thủ định dạng kém hơn một chút. Hậu kiểm trích dẫn và câu từ chối mẫu kiểm tra bằng luật đã có trong pipeline.
- Cả hai cùng chạy trong lưới; model nào làm mặc định cho bản demo được chốt theo kết quả (mục 13).

### Rerank: chỉ dùng `Qwen3-Reranker-4B` (Option A: 8B)

- Bản 4B là model đứng đầu benchmark rerank tiếng Việt: 69,1 MAP, so với bge-reranker-v2-m3 63,6. Bản 8B không có trong benchmark đó.
- Theo model card của Qwen, 4B và 8B gần như ngang nhau: MMTEB-R 72,74 so với 72,94, MTEB-Code 81,20 so với 81,22, MTEB-R tiếng Anh 69,76 so với 69,02.
- Giá bằng một nửa 8B, đủ dùng cho cả hệ thống lẫn thí nghiệm, nên Option B chỉ giữ một reranker.

### Không đổi model, chỉ đổi cách gửi

- `gemini-3.8-flash` viết bộ câu hỏi qua Batch API: cùng model nên cùng chất lượng, giá giảm 50%. Batch trả kết quả trong vòng 24 giờ và giá tăng gấp đôi từ 01/01/2027, nên gửi trước 24/12.

### Giữ nguyên `gemini-embedding-2`

- Đây là khâu ảnh hưởng chất lượng tiếng Việt nhiều nhất. Benchmark cộng đồng 12/2026 (native / QA): gemini-embedding-2 75,9 / 88,0; Cohere embed-5-pro 72,8 / 84,7; voyage-4-lite 69,1 / 84,5.
- Dẫn đầu truy xuất tài liệu dạng ảnh đa ngôn ngữ (Miracl-Vision 76,1) và gần đầu khi truy vấn chéo ngôn ngữ Việt hỏi, tài liệu Anh (57,7).

### Phương án đã loại vì làm giảm hiệu năng

- Embedding Voyage free tier: tiếng Việt kém rõ (69,1 so với 75,9).
- Embedding `pplx-embed-v2-context-0.6b`: tiếng Việt gần ngang (74,0) nhưng chỉ nhận văn bản, không thay được nhánh thị giác, và chỉ tiết kiệm ~1 USD.
- `Qwen3-Reranker-0.6B`: 65,5 so với 69,1 MAP trên benchmark tiếng Việt.
- `Qwen3.5-9B` làm model mô tả ảnh: OCR 85,5%, thấp hơn Gemini khoảng 7,6 điểm.
- Giảm số câu hỏi: trái yêu cầu đề án.

## 4. Kiến trúc tổng thể

```mermaid
flowchart LR
  subgraph offline [Offline ingest]
    rawDocs["PDF, DOCX, PPTX, MD"] --> pdfParse["PyMuPDF: text + ảnh trang"]
    rawVideo["MP4 + vi.vtt"] --> vttParse["Khử lặp VTT + cửa sổ thời gian"]
    rawVideo --> frames["ffmpeg keyframe + pHash"]
    rawImg["PNG, JPG, HEIC"] --> imgNorm["Chuẩn hóa ảnh"]
    pdfParse --> caption["Ling 3.0 Flash VL: OCR + mô tả"]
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
    api --> bm25R["R1 BM25"]
    api --> denseR["R2 Dense"]
    api --> visR["Visual"]
    bm25R --> rrf["R3 RRF"]
    denseR --> rrf
    visR --> rrf
    rrf --> rerank["R4 Qwen3-Reranker-4B"]
    rerank --> gate{"Điểm rerank vượt ngưỡng?"}
    gate -->|"có"| gen["Qwen3.5 sinh câu trả lời + trích dẫn"]
    gate -->|"không"| refuse["Câu từ chối mẫu"]
    gen --> webUI
    refuse --> webUI
  end
  subgraph evalLoop [Đánh giá]
    qaSet["1.100 câu: gemini-3.8-flash Batch"] --> runner["Lưới 4 cấu hình truy vấn x 4 model sinh"]
    runner --> judge["Judge gpt-oss-120b"]
    judge --> report["Chỉ số + bootstrap + kiểm định judge"]
  end
  textIdx -.-> denseR
  bm25Idx -.-> bm25R
  visIdx -.-> visR
```

## 5. Dữ liệu: kho lớn và mở rộng được

- Nạp toàn bộ 10 môn trong [data/rag-uit-cntt](../data/rag-uit-cntt), gồm cả giáo trình tiếng Anh, đề thi thử và đáp án, sổ tay, slide.
- Bù video còn thiếu bằng [data/rag-uit-cntt/_index/tai-video-con-thieu.sh](../data/rag-uit-cntt/_index/tai-video-con-thieu.sh). Script cần cookie YouTube nên hai bạn tự chạy.
- Thêm môn mới: tạo `data/rag-uit-cntt/<MÃ>--<slug>/` theo cấu trúc hiện có (`pdf/`, `pptx/`, `docx/`, `video/`, `image/`, `khac/`). Ingest chỉ xử lý file mới hoặc đã đổi nội dung (so theo hash).
- Thống kê kho cho báo cáo: số file theo loại, số trang, giờ video, số đơn vị theo modality, tổng token.
- BM25 dùng `bm25s` (ma trận thưa), bọc thành retriever LangChain riêng, để vẫn nhanh khi kho vượt vài trăm nghìn đơn vị.

## 6. Cấu trúc repo

```
rag_elearning/
  data/                          # học liệu, chỉ đọc
  docs/                          # plan, ghi chú
  configs/models.yaml            # model cho từng khâu
  configs/experiments/grid.yaml  # lưới 4 cấu hình truy vấn x 4 model sinh
  src/rag/
    core/        schema.py, config.py, cache.py (SQLite), lifecycle.py (kiểm tra model còn hoạt động)
    providers/   gemini.py, deepinfra.py, openrouter.py, openai_judge.py, groq_asr.py
    ingest/      catalog.py, pdf.py, office.py, markdown.py, vtt.py, frames.py, images.py, caption.py, chunk.py
    index/       chroma_store.py, bm25s_store.py, build.py
    retrieve/    retrievers.py (R1-R4), rerank.py, refusal.py, query_rewrite.py
    generate/    prompts.py, graph.py (LangGraph), citations.py
    api/         main.py (FastAPI)
  eval/
    qa_generate.py, qa_filter.py, qa_spotcheck/      # bộ 1.100 câu
    ocr_check.py                                     # bài thử OCR 50 ảnh
    run_grid.py                                      # phần 1 + phần 2, chạy song song, có checkpoint
    judge_retrieval.py, judge_answer.py, rubrics/    # LLM judge
    metrics.py, bootstrap.py, judge_agreement.py
  web/                           # Next.js
  artifacts/                     # units.parquet, pages/, frames/, chroma/, bm25s/, cache.sqlite (gitignore)
```

Python hệ thống là 3.15, quá mới với nhiều thư viện ML, nên dùng `uv` với Python 3.12 (`/opt/homebrew/bin/python3.12` có sẵn). ffmpeg, `soffice`, Node 22 và pnpm đã cài.

## 7. Đơn vị tri thức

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

## 8. Luồng offline

- PDF: PyMuPDF lấy text theo trang và render ảnh trang.
  - Phân loại `slide` hay `document` theo tỷ lệ khung trang (ngang 16:9 hoặc 4:3) và mật độ chữ.
  - Trang không có lớp chữ, hoặc chữ lỗi font VNI/TCVN3: OCR bằng model mô tả ảnh.
  - Chia chunk khoảng 500 token, chồng lấn 80 token, không cắt qua ranh giới trang.
- DOCX/PPTX: chuyển sang PDF bằng `soffice --headless --convert-to pdf`, rồi đi chung pipeline PDF.
- Bỏ qua: `*.vi-orig.vtt` (giống hệt `.vi.vtt`), `*.en.vtt`, `*.info.json`, `.DS_Store`.
- VTT: chỉ lấy dòng có thẻ `<c>` (phần chữ mới của mỗi cue) kèm mốc thời gian, rồi cắt cửa sổ 60–90 giây (chồng lấn 15 giây) tại ranh giới câu.
- Video thiếu phụ đề (IT001 buổi 09): Groq Whisper.
- Keyframe: ffmpeg lấy 1 khung mỗi 4 giây, loại khung gần trùng bằng pHash (khoảng cách Hamming ≤ 6), gắn với đoạn transcript cùng thời điểm.
- Mô tả/OCR: keyframe, ảnh rời và trang ít chữ đi qua model mô tả ảnh. Kết quả JSON gồm `ocr_text`, `description`, `has_diagram`.
- Embedding: gửi theo lô bằng Batch API, cache theo `sha256(content + model)`. Đơn vị thị giác nhúng dạng `[ảnh, caption]`.

## 9. Luồng online

- Truy xuất song song ba nhánh, mỗi nhánh lấy top 30, hợp nhất bằng RRF không trọng số (`EnsembleRetriever` của `langchain_classic`, `c=60`, `id_key="unit_id"`). Rerank bằng một compressor tự viết gọi DeepInfra:

```python
resp = httpx.post(f"https://api.deepinfra.com/v1/inference/{RERANK_MODEL}",
                  headers=auth, json={"queries": [query], "documents": texts,
                                      "instruction": RERANK_INSTRUCTION})
scores = resp.json()["scores"]
```

- Từ chối câu ngoài phạm vi qua hai lớp:
  - Điểm rerank cao nhất dưới ngưỡng τ (hiệu chỉnh trên tập dev) thì trả câu từ chối mẫu cố định.
  - Prompt yêu cầu model trả đúng câu mẫu đó khi ngữ cảnh không đủ. Với R1–R3 (không có rerank), đây là lớp từ chối duy nhất.
  - Câu mẫu cố định giúp phát hiện từ chối bằng luật; judge chỉ xử lý các ca mơ hồ.
- Sinh câu trả lời (mặc định `Qwen3.5-35B-A3B`): văn bản kèm tối đa 4 ảnh, trích dẫn dạng `[n]`, hậu kiểm loại bỏ trích dẫn không có trong ngữ cảnh. Stream qua SSE; lịch sử hội thoại lưu bằng checkpointer SQLite của LangGraph.
- Viết lại truy vấn (khôi phục dấu, thêm bản dịch tiếng Anh) chỉ bật khi chạy thật. Thí nghiệm dùng nguyên câu hỏi gốc cho mọi tổ hợp.

## 10. Bộ câu hỏi đánh giá (1.100 câu)

- Câu ngoài phạm vi (100): viết theo phong cách từng nhóm, ví dụ hỏi về một slide hay một đoạn video không có trong kho. Trộn câu hoàn toàn ngoài lề với câu gần chủ đề nhưng kho không có.
- Chia tập phân tầng theo môn × nhóm: 10% dev (chỉnh prompt và ngưỡng τ), 90% test (chỉ dùng để báo cáo).
- Quy trình sinh:
  1. Lấy mẫu đơn vị hạt giống theo môn × nhóm. Nhóm đa nguồn ghép 2–3 đơn vị khác modality cùng chủ đề, tìm bằng độ tương đồng embedding.
  2. `gemini-3.8-flash` (Batch) viết câu hỏi, đáp án tham chiếu, `gold_unit_ids` và độ khó. Nhóm slide/hình ảnh được gửi kèm ảnh; nhóm video được gửi kèm transcript. Sinh dư khoảng 1,5 lần để còn lọc.
  3. Lọc tự động: bỏ câu trùng (cosine > 0,9), bỏ câu chép nguyên văn tài liệu (ROUGE-L cao), và dùng judge xác nhận câu hỏi trả lời được từ gold với đáp án đúng.
  4. Câu ngoài phạm vi chỉ được giữ khi top-20 truy xuất không có đơn vị nào trả lời được (judge xác nhận).
  5. Kiểm tay ngẫu nhiên 10% (~110 câu) và báo cáo tỷ lệ chấp nhận.

## 11. Thiết kế thí nghiệm đánh giá

Đánh giá tách làm hai phần: **phần truy vấn** và **phần LLM trả lời**. Cả hai dùng cùng bộ 1.100 câu, và mọi cấu hình truy vấn đều được ghép với mọi model sinh.

Bốn cấu hình truy vấn, dùng chung cho cả hai phần:

- R1 Keyword: BM25 trên văn bản + caption/OCR (tìm kiếm truyền thống).
- R2 RAG chỉ dense: `gemini-embedding-2` trên collection text.
- R3 Hybrid: dense text + BM25 + visual, hợp nhất RRF.
- R4 Hybrid + rerank (hệ thống đầy đủ): R3 rồi `Qwen3-Reranker-4B`.

Mọi cấu hình dùng nguyên câu hỏi gốc, không viết lại truy vấn.

### Phần 1: đánh giá truy vấn (4 cấu hình, top-K)

- Chạy 4 cấu hình trên 1.000 câu trong phạm vi; mỗi cấu hình trả về top-10. Kết quả truy vấn không phụ thuộc model sinh, nên phần này chỉ có 4 lượt chạy.
- LLM judge (`gpt-oss-120b`) chấm độ liên quan của từng kết quả trong top-10:
  - Gộp mọi cặp (câu hỏi, đơn vị) xuất hiện trong top-10 của 4 cấu hình, bỏ trùng, và chấm mỗi cặp đúng một lần (kiểu pooling của TREC). Mỗi lần gọi chấm tối đa 10 đơn vị, thứ tự xáo trộn; đơn vị thị giác được chấm qua caption + OCR.
  - Thang điểm: 0 không liên quan, 1 liên quan một phần, 2 chứa câu trả lời.
- Chỉ số tại K = 1, 5, 10: Precision@K, Hit Rate@K, nDCG@K, MRR, và Recall@K tính trên tập liên quan đã gộp.
- Mốc khách quan: Hit@K và Recall@K theo `gold_unit_ids` của bộ câu hỏi.
- 100 câu ngoài phạm vi không có kết quả đúng nên không tính chỉ số truy vấn. Chúng được dùng để hiệu chỉnh ngưỡng từ chối τ (trên tập dev) và được đo ở phần 2.
- Phân tích theo nhóm câu hỏi (văn bản/PDF, slide, video, hình ảnh, đa nguồn), môn và độ khó.

### Phần 2: đánh giá LLM trả lời (mọi cấu hình × mọi model, bằng LLM judge)

- Lưới đầy đủ: 4 cấu hình truy vấn × 4 model sinh (`Qwen3.5-4B`, `Qwen3.5-35B-A3B`, `Qwen3.5-27B`, `Qwen3.5-122B-A10B`) = 16 tổ hợp × 1.100 câu = 17.600 câu trả lời.
- Kết quả truy vấn của mỗi cấu hình được cache từ phần 1 và dùng chung cho cả 4 model, nên mọi model nhận đúng cùng một ngữ cảnh.
- LLM judge (`gpt-oss-120b`) chấm từng câu trả lời. Judge thấy câu hỏi, đáp án tham chiếu, ngữ cảnh đã truy xuất và câu trả lời, không thấy tên tổ hợp:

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
  - Hai model tier vừa (35B-A3B với 27B) trên từng cấu hình truy vấn.
  - Theo nhóm câu hỏi, môn và độ khó.

### Độ tin cậy của judge, thống kê và tái lập

- Kiểm định judge:
  - Hai bạn gán nhãn tay khoảng 150 cặp truy xuất (phần 1) và 100 câu trả lời (phần 2), lấy mẫu phân tầng theo cấu hình và tổ hợp (khoảng 3–4 giờ).
  - `gpt-oss-120b` và `gpt-6.1-terra` cùng chấm mẫu này (thêm khoảng 1 USD). Báo cáo accuracy, Cohen's kappa và hướng lệch của từng judge so với người.
  - Nếu kappa của `gpt-oss-120b` ở phần 2 dưới 0,6: chấm lại phần 2 bằng `gpt-6.1-terra`, hoặc trên toàn lưới (thêm ~70 USD), hoặc trên một mẫu phân tầng 30% câu hỏi (thêm ~20 USD) rồi báo cáo kèm khoảng tin cậy.
- Thống kê: bootstrap ghép cặp 10.000 lần, khoảng tin cậy 95% cho hiệu số giữa các cấu hình (phần 1) và giữa các tổ hợp (phần 2).
- Tái lập: cache mọi lần gọi API, ghi model id và ngày chạy, lưu kết quả thô vào `eval/runs/<timestamp>/`. Chạy song song theo giới hạn tốc độ của từng nhà cung cấp, có checkpoint theo (tổ hợp, câu hỏi) để chạy tiếp được khi bị ngắt. Ước tính 1–2 giờ cho sinh câu trả lời và chừng đó cho judge.

## 12. Giao diện (Next.js)

- Chat dạng stream; trích dẫn là chip có thể bấm.
- Trình xem nguồn: PDF.js mở đúng `#page=N`; video HTML5 đặt `currentTime=t_start`, có link YouTube `?t=` dự phòng.
- Trang tìm kiếm và quản lý tài liệu theo môn; tải file lên thì ingest riêng file đó.

## 13. Kiểm chứng và chốt cấu hình mặc định

| Việc | Khi nào | Cách làm | Kết quả |
|---|---|---|---|
| Bài thử OCR 50 ảnh tiếng Việt (keyframe + slide), so với bản chép tay | Sau khi trích keyframe, trước khi mô tả ~35.000 ảnh | Ling 3.0 Flash VL với `gemini-3.1-flash-lite` | Ling nếu thấp hơn không quá 2 điểm; nếu không, thử Qwen3.8 Flash, rồi Gemini |
| Chọn model sinh mặc định cho bản demo | Sau phần 2 | So 35B-A3B với 27B trên R4 | Giữ 35B-A3B nếu tỷ lệ đạt thấp hơn 27B không quá 2 điểm, vì nhanh hơn khoảng 4 lần |

## 14. Lộ trình (18/12 đến 18/01)

- 18–20/12: repo (uv, Python 3.12), config, wrapper các nhà cung cấp, cache, catalog; smoke test truy xuất tiếng Việt với 20 câu.
- 20–23/12: ingest toàn bộ; **bài thử OCR 50 ảnh**, chốt model mô tả ảnh; batch mô tả; lập chỉ mục.
- 22–27/12: sinh và lọc bộ 1.100 câu (gửi Batch trước 24/12); R1–R4; LangGraph; FastAPI; `run_grid.py`.
- 27–30/12: phần 1 (4 cấu hình truy vấn, judge chấm top-K) và phần 2 (16 tổ hợp, judge chấm câu trả lời); chốt model sinh mặc định.
- 30/12–04/01: Next.js; nhãn tay để kiểm định judge (dùng judge dự phòng nếu cần); thống kê; phân tích lỗi.
- 04–18/01: viết báo cáo và demo.

## 15. Rủi ro và cách xử lý

- Model API ngừng hoạt động giữa chừng (đã xảy ra với GPT-5-mini): mọi model nằm trong config; `lifecycle.py` kiểm tra trước khi chạy lưới; cache toàn bộ output.
- Ling xử lý dấu tiếng Việt kém: bài thử OCR phát hiện trước khi tốn tiền cho ~35.000 ảnh.
- `gpt-oss-120b` yếu hơn ở tiếng Việt: kiểm định bằng nhãn tay và đối chiếu với `gpt-6.1-terra`.
- Judge thường khắt khe hơn người: báo cáo cả hai hướng lỗi.
- Chạy lưới 17.600 câu trả lời bị giới hạn tốc độ hoặc lỗi mạng: checkpoint theo (tổ hợp, câu hỏi), thử lại có giãn cách, chạy tiếp từ chỗ dừng.
- Câu hỏi do LLM sinh dễ trùng từ với tài liệu, làm lợi cho BM25: lọc ROUGE-L, yêu cầu diễn đạt lại.
- PDF tiếng Việt lỗi font hoặc bản scan: OCR bằng model mô tả ảnh. Video 480p làm OCR chữ nhỏ kém: bù bằng transcript và ảnh trang PDF tương ứng.
- Video thiếu dữ liệu: IT001 buổi 09 chạy Groq Whisper; IT001 buổi 10 bù bằng script tải video.

## 16. Chi phí ước tính thô

Đơn giá cho một lượt chạy 1.100 câu, giả định mỗi câu khoảng 5.000 token ngữ cảnh (8 đoạn + 1–2 ảnh), câu trả lời khoảng 400 token, và khoảng 90 ứng viên được rerank:

| Hạng mục | Mỗi lượt |
|---|---|
| Sinh câu trả lời: 4B / 35B-A3B / 27B / 122B-A10B | ~0,25 / 1,2 / 2,6 / 2,4 USD |
| Judge chấm câu trả lời: `gpt-oss-120b` / `gpt-6.1-terra` | ~0,3 / 4,3 USD |
| Judge chấm top-10 (mỗi cấu hình truy vấn): `gpt-oss-120b` / `gpt-6.1-terra` | ~0,3 / 3,7 USD |
| Rerank `Qwen3-Reranker-4B` | ~1,1 USD |

Tổng:

- Một lần cho cả đồ án: embedding ~5 USD, mô tả ảnh với Ling ~4 USD, viết bộ câu hỏi ~3,5 USD.
- Phần 1: rerank ~1 USD; judge chấm top-10 cho 4 cấu hình ~1,2 USD.
- Phần 2: sinh 17.600 câu trả lời ~26 USD; judge chấm 17.600 câu trả lời ~5 USD.
- Judge đối chiếu trên mẫu nhãn tay: ~1 USD.
- Cộng khoảng 46 USD; thêm dự phòng 30%: **khoảng 45–60 USD**.

Trường hợp xấu hơn:

- Mô tả ảnh phải quay về Gemini: thêm ~11 USD.
- Judge dự phòng chấm lại phần 2: thêm ~20 USD (mẫu 30%) hoặc ~70 USD (toàn lưới).
- Xấu nhất (cả hai, chấm lại toàn lưới): khoảng 130 USD.

## 17. Thay đổi so với đề cương (cần ghi trong báo cáo)

- Model Qwen3 chạy local (0.6B–2B) thay bằng model qua API: `gemini-embedding-2`, `Qwen3-Reranker-4B`, bốn model Qwen3.5.
- Phạm vi 3 môn / 400 câu mở rộng thành 10+ môn / 1.100 câu, gồm 100 câu ngoài phạm vi.
- Đánh giá tách hai phần: truy vấn (4 cấu hình, top-K) và LLM trả lời (lưới 4 cấu hình × 4 model sinh).
- RAGAs thay bằng LLM judge với rubric riêng, có kiểm định bằng nhãn tay.

## 18. Danh sách việc

- [ ] Dựng repo bằng uv + Python 3.12, cấu trúc src/rag + eval, configs/models.yaml, configs/experiments/grid.yaml, .env, cache SQLite
- [ ] Wrapper Gemini, DeepInfra, OpenRouter, OpenAI (judge đối chiếu), Groq; cache và giới hạn tốc độ; smoke test 20 câu tiếng Việt
- [ ] Bù video thiếu, quy trình thêm môn mới, script thống kê kho
- [ ] Catalog + PDF (PyMuPDF, phân loại tài liệu/slide), DOCX/PPTX qua soffice, Markdown, tạo KnowledgeUnit
- [ ] Khử lặp VTT + cửa sổ thời gian, keyframe ffmpeg + pHash, Whisper cho video thiếu phụ đề
- [ ] Bài thử OCR 50 ảnh tiếng Việt: Ling 3.0 Flash VL với `gemini-3.1-flash-lite`, chốt model mô tả ảnh
- [ ] Batch OCR + mô tả cho keyframe, ảnh rời, trang ít chữ
- [ ] `gemini-embedding-2` vào Chroma text/visual + bm25s; nạp tăng dần theo hash file
- [ ] R1 BM25, R2 dense, R3 hybrid RRF, R4 hybrid + `Qwen3-Reranker-4B`; ngưỡng từ chối τ
- [ ] LangGraph sinh câu trả lời có trích dẫn với 4 model Qwen3.5, hậu kiểm trích dẫn, câu từ chối mẫu
- [ ] FastAPI: /chat (SSE), /search, /source, /files, /courses
- [ ] Sinh 1.100 câu bằng `gemini-3.8-flash` Batch (gửi trước 24/12), lọc tự động, kiểm tay 10%
- [ ] `run_grid.py`: phần 1 (4 cấu hình truy vấn) và phần 2 (16 tổ hợp × 1.100 câu), chạy song song có checkpoint
- [ ] Judge `gpt-oss-120b`: phần 1 chấm top-K có pooling, phần 2 chấm 17.600 câu trả lời; bootstrap 10.000 lần
- [ ] Nhãn tay khoảng 150 cặp truy xuất + 100 câu trả lời; đối chiếu `gpt-oss-120b` với `gpt-6.1-terra`; dùng judge dự phòng nếu kappa dưới 0,6
- [ ] Chốt model sinh mặc định cho bản demo theo quy tắc mục 13
- [ ] Next.js: chat stream, chip trích dẫn, trình xem PDF/slide/video, tìm kiếm, quản lý tài liệu
- [ ] Bảng kết quả phần 1 theo cấu hình × K, phần 2 theo tổ hợp; phân tích theo nhóm / môn / độ khó, tương tác truy vấn × model, phân tích lỗi; ghi phần thay đổi so với đề cương

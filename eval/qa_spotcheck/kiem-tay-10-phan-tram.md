# Phiếu kiểm tay 10% câu hỏi

- Bộ câu hỏi: `eval/data/qa_demo_plan.jsonl`
- Tổng số câu: 300
- Mẫu kiểm tay: 30 câu, bằng 10%
- Cách lấy mẫu: phân tầng theo môn × nhóm và theo nhóm của câu ngoài phạm vi. Mỗi tầng có 20 câu, lấy ngẫu nhiên 2 câu với seed 20261221.
- Người kiểm điền **Chấp nhận** hoặc **Loại**, kèm lý do nếu loại.

## Tiêu chí

Câu trong phạm vi được chấp nhận khi:

1. Câu hỏi rõ nghĩa và hỏi kiến thức của môn học.
2. Câu hỏi thuộc đúng nhóm đã ghi: văn bản/PDF, slide, video, hình ảnh hoặc đa nguồn.
3. Đáp án tham chiếu đúng.
4. Các đơn vị trong `gold_unit_ids` có nội dung hỗ trợ đáp án.
5. Câu hỏi không chép nguyên văn tài liệu và không trùng một câu khác trong bộ.

Câu ngoài phạm vi được chấp nhận khi:

1. Câu hỏi không trả lời được bằng học liệu IT002 và IT003.
2. Câu hỏi không tự nói rằng nội dung nằm ngoài học liệu.
3. Câu hỏi vẫn mang phong cách của nhóm đã ghi.

Tỷ lệ chấp nhận = số câu được chấp nhận / số câu trong mẫu.

## Danh sách mẫu

| # | ID | Môn | Nhóm | Tập | Kết quả kiểm tay | Lý do |
|---:|---|---|---|---|---|---|
| 1 | p072 | IT002 | hình ảnh | dev |  |  |
| 2 | p073 | IT002 | hình ảnh | test |  |  |
| 3 | p105 | IT002 | đa nguồn | test |  |  |
| 4 | p108 | IT002 | đa nguồn | test |  |  |
| 5 | p034 | IT002 | slide | test |  |  |
| 6 | p039 | IT002 | slide | test |  |  |
| 7 | p019 | IT002 | văn bản/PDF | test |  |  |
| 8 | p016 | IT002 | văn bản/PDF | test |  |  |
| 9 | p052 | IT002 | video | dev |  |  |
| 10 | p057 | IT002 | video | test |  |  |
| 11 | p174 | IT003 | hình ảnh | test |  |  |
| 12 | p182 | IT003 | hình ảnh | test |  |  |
| 13 | p201 | IT003 | đa nguồn | test |  |  |
| 14 | p191 | IT003 | đa nguồn | test |  |  |
| 15 | p147 | IT003 | slide | test |  |  |
| 16 | p131 | IT003 | slide | test |  |  |
| 17 | p113 | IT003 | văn bản/PDF | test |  |  |
| 18 | p125 | IT003 | văn bản/PDF | test |  |  |
| 19 | p161 | IT003 | video | test |  |  |
| 20 | p148 | IT003 | video | dev |  |  |
| 21 | p273 | ngoài phạm vi | hình ảnh | test |  |  |
| 22 | p277 | ngoài phạm vi | hình ảnh | test |  |  |
| 23 | p289 | ngoài phạm vi | đa nguồn | test |  |  |
| 24 | p286 | ngoài phạm vi | đa nguồn | test |  |  |
| 25 | p225 | ngoài phạm vi | slide | test |  |  |
| 26 | p228 | ngoài phạm vi | slide | test |  |  |
| 27 | p217 | ngoài phạm vi | văn bản/PDF | test |  |  |
| 28 | p209 | ngoài phạm vi | văn bản/PDF | test |  |  |
| 29 | p260 | ngoài phạm vi | video | test |  |  |
| 30 | p255 | ngoài phạm vi | video | test |  |  |

## Nội dung từng câu

### 1. p072 — IT002, hình ảnh

**Câu hỏi:** Trong hình, theo bài giảng thì một chương trình hướng đối tượng bao gồm những gì?

**Đáp án tham chiếu:** Tập các đối tượng có quan hệ với nhau

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** dev

**Nguồn vàng:**

1. `fade3b41f26718d479f8292d8369b0b34ec7dae0` — keyframe, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-01-gioi-thieu/dI20129kyyI.mp4, 796s
   - Ảnh: `artifacts/frames/c165820e335d6e5b/keep/f-00200.jpg`
   - Nội dung: Được chưa? Rồi như vậy đây là cái định nghĩa về lập trình hướng đối tượng các anh chị có thể đọc qua ha. Định nghĩa về **OCR chữ trên ảnh:** 1.3 Lập trình hướng đối tượng (tt) - Lập trình hướng đối tượng là phương pháp lập trình lấy đối tượng làm nền tảng để xây dựng chương trình. - Một chương trình hướng đối tượng sẽ bao gồm tập các đối tượng có quan hệ với nhau. **Mô tả ngắn bằng tiếng Việt:** Slide này giới thiệu về "Lập trình hướng đối tượng" (Object-Oriented Programming - OOP), một phương pháp lập trình dựa trên việc sử dụng các đối tượng làm nền tảng để xây dựng chương trình. Một chương trình hướng đối tượng sẽ bao gồm nhiều đối tượng có mối quan hệ với nhau. Slide này là phần tiếp the…

**Kết quả kiểm tay:** 

**Lý do:** 

### 2. p073 — IT002, hình ảnh

**Câu hỏi:** Trong hình, những phương thức được sử dụng để xây dựng đối tượng cPhanSo nằm trong phần nào?

**Đáp án tham chiếu:** phương thức thiết lập

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `5268ff362b22c5f3fe5f495b8e077fb19052821a` — keyframe, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-04-khoi-tao-ham-ban/xoQCbdzOBf4.mp4, 3080s
   - Ảnh: `artifacts/frames/bc8e5550783ed22a/keep/f-00771.jpg`
   - Nội dung: mình đã có học và tôi demo code mình vẫn còn đây. Đó. Thay vì mình định nghĩa một lọt các contractor giờ chúng ta định nghĩa Dưới đây là nội dung OCR và mô tả ngắn bằng tiếng Việt: --- **OCR (chữ trên ảnh):** `cpp #pragma once #include "iostream" using namespace std; class cPhanSo { private: //Thành phần dữ liệu int iTuSo, iMauSo; public: //Phương thức thiết lập cPhanSo(int tu = 0, int mau = 1); cPhanSo(int); cPhanSo(const cPhanSo&); //Các hàm get/set int LayTuSo(); int LayMauSo(); };`  --- **Mô tả ngắn (tiếng Việt):**

**Kết quả kiểm tay:** 

**Lý do:** 

### 3. p105 — IT002, đa nguồn

**Câu hỏi:** Trong bài giảng về lập trình hướng đối tượng, người giảng dạy đã đề cập đến chức năng đặc biệt nào của C++ cho phép thêm kiểu mới và kiểm tra kiểu, một khả năng mà ngôn ngữ chuẩn không có?

**Đáp án tham chiếu:** dynamic C

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `ff5caaf76bd7366aa78d0a69e04e941d59ab776f` — keyframe, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-09-da-hinh/SfCY5JoJ5yU.mp4, 1024s
   - Ảnh: `artifacts/frames/20b5ba1fe8513d04/keep/f-00257.jpg`
   - Nội dung: ra hàm men tôi làm viền cái chỗ này ha. Tôi minh họa chỗ này ha. Đây các anh chị Dưới đây là nội dung OCR và mô tả ngắn bằng tiếng Việt: --- **OCR (chữ trên ảnh):** `cpp #include "cSinhVienCD.h" #include "cSinhVienDH.h" int main() { /*cSinhVienDH s1; cSinhVienCD s2;*/ cSinhVien *s1 = new cSinhVienDH; cSinhVien *s2 = new cSinhVienCD; s1-> }`  --- **Mô tả ngắn (tiếng Việt):** Đây là một đoạn mã C++ trong môi trường Visual Studio, thuộc dự án "VDUOCThua". Mã này khai
2. `ce5b39e83f7bef3ba9aafd53d6d0276ab48b5002` — transcript, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-09-da-hinh/SfCY5JoJ5yU.vi.vtt, 7250s
   - Nội dung: mở rộng á thì nó có cái dynamic C nó cho phép mình add kiểu và kiểm tra kiểu. Tức là dựa trên tương tự như những cái toán tử kiểm tra kiểu á thì vẫn được ha. Đó là mở mở rộng còn suy chuẩn suy cộng cộng chuẩn là nó chưa có. Rồi ok như vậy bây giờ chúng ta quay trở lại chúng ta theo dõi cái phần tôi share lại cái màn hình ha. Rồi ok chắc là thấy hết rồi đúng không? Giờ chúng ta quay trở lại chúng ta theo dõi cái phần à còn lại à đó là một số cái vấn đề nâng cao trong quá trình chúng ta giải quyết cái bài toán đa hình nữa là xong ha. Sau đó mình còn thời gian thì mình tổng hợp lại cái vấn đề thực hành để mình hiểu rõ bởi vì hôm nay là nội dung của mình là cái chương cuối cùng rồi. Rồi sau đó l…

**Kết quả kiểm tay:** 

**Lý do:** 

### 4. p108 — IT002, đa nguồn

**Câu hỏi:** Lớp cha chứa hàm thuần ảo thì có được dùng để tạo lập đối tượng trực tiếp không?

**Đáp án tham chiếu:** không được

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `f37b2f49df64b528df1c9e464239d968c640de3a` — transcript, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-09-da-hinh/SfCY5JoJ5yU.vi.vtt, 8496s
   - Nội dung: thì như vậy chắc chắn là lỗi này. Bởi vì lúc này là gì? Mình đi tạo lập đối tượng rồi đó. Còn chỗ này là khai báo con trỏ. Thì con trỏ mình biết rồi. Khi mình khai báo con trỏ thì ban đầu nó sẽ là nuôi nó chưa cấp phát mà. Rồi nhưng mà cái này là mình cố tình mình cấp phát cái lớp cha. Còn bây giờ nếu mà cấp phát lớp con thì không sao hết. Ví dụ ngay chỗ này tôi real rectangle đúng không? Đó thì không nổi. Được chưa? Rồi không biết là có anh chị nào có câu hỏi hay là có vấn đề thắc mắc chỗ này nữa không? Rồi quay trở lại câu họ vấn đề ở trên của Hoàng Quy. Vậy vậy lớp mà có chứa hàm thuần ảo là không được dùng lớp đó để tạo đối tượng luôn. Rồi chính xác đó thì thông qua ví dụ nãy giờ mình đó…
2. `ab129be2877e16ed006222a431223574e79f4120` — keyframe, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-09-da-hinh/SfCY5JoJ5yU.mp4, 8164s
   - Ảnh: `artifacts/frames/20b5ba1fe8513d04/keep/f-02042.jpg`
   - Nội dung: các anh chị thấy ha đây nó nằm ở bên đây thì bây giờ tôi đưa qua đây cho các anh chị dễ hình dung đây là cái lớp cha rồi **OCR chữ trên ảnh:** `Ví dụ class Shape //Abstract { public : //Pure virtual Function virtual void draw() = 0; }; Shape virtual void draw() Circle public void print() Triangle public void draw()` --- **Mô tả ngắn bằng tiếng Việt:** Đây là một ví dụ về lập trình hướng đối tượng (OOP) trong C++, minh họa khái niệm **hình trừu tượng (abstract class)** và **hàm thuần ảo (pure virtual function)**. Class `Shape` là một class trừu tượng, không thể tạo đối tượng trực tiếp từ nó, vì nó chứa một hàm thuần ảo `draw()` — nghĩa là bất kỳ class kế

**Kết quả kiểm tay:** 

**Lý do:** 

### 5. p034 — IT002, slide

**Câu hỏi:** Là con của BaseClass_1, SubClass1 có phương thức nào mà BaseClass_1 không có?

**Đáp án tham chiếu:** diff()

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `5413ea732fda27f54e0e97f0a4192f8790b7b6db` — page_image, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/pdf/on-tap-study-with-me/oop-study-with-me.pdf, trang 4
   - Ảnh: `artifacts/pages/01b6e3524558f4e7/p0004.jpg`
   - Nội dung: Con trỏ trong kế thừa: + Con trỏ trỏ đến lớp cha có thể trỏ đến các đối tượng của lớp con nhưng con trỏ trỏ đến đối tượng thuộc lớp con không thể trỏ đến các đối tượng thuộc lớp cha. SubClass1* A; A = new SubClass2; //Hợp lệ A = new BaseClass_1; //Lỗi biên dịch do không có phương thức chuyển từ lớp cha thành lớp con + Có thể ép kiểu để con trỏ trỏ đến đối tượng thuộc lớp con trỏ đến đối tượng thuộc lớp cha. //giả sử có phương thức void print(); trong BaseClass_1 //giả sử có phương thức void diff(); trong SubClass1 SubClass1* A = new SubClass1; A->diff(); ((BaseClass_1*)A)->print(); ((BaseClass_1*)A)->diff(); Mặc dù có thể ép kiểu như trên, tuy nhiên sẽ làm mất dữ liệu. Như trên thì con trỏ A…

**Kết quả kiểm tay:** 

**Lý do:** 

### 6. p039 — IT002, slide

**Câu hỏi:** Để xây dựng tính đa hình trong C++, phương thức nào cần được đặt ở lớp cha?

**Đáp án tham chiếu:** phương thức ảo

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `b9a91cc2ad6b1d508bf2322f31e2ef1df279759d` — page_image, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/pdf/on-tap-study-with-me/oop-study-with-me.pdf, trang 7
   - Ảnh: `artifacts/pages/01b6e3524558f4e7/p0007.jpg`
   - Nội dung: Câu lệnh Kiểu đối tượng thực thi Phương thức thực thi Kết quả x->keu() Thu Thu::keu() None x->keuAgain() Thu Cho::keuAgain() Grrrr, j bat keu hoai ((Cho*) x)->keu() Cho Cho::keu() Gau gau ((Cho*) x)->keuAgain() Cho Cho::keuAgain() Grrrr, j bat keu hoai Tương tự, phương thức Thu::keuAgain() đã được ghi đè bởi Cho::keuAgain() Từ đó ta có thể thấy rằng tính đa hình có thể được sử dụng để đảm bảo việc một đối tượng thực thi đúng chức năng của nó mà không cần phải ép đối tượng đó về lớp của nó. Để xây dựng tính đa hình trong C++, ta cần xây dựng các phương thức ảo ở lớp cha. Trở về bài toán A->print() ở phần kế thừa thì ta sẽ xử lí dễ dàng bằng cách biến phương thức print ở BaseClass thành phương…

**Kết quả kiểm tay:** 

**Lý do:** 

### 7. p019 — IT002, văn bản/PDF

**Câu hỏi:** Lớp con nên dùng phương thức nào để khởi tạo dữ liệu cho các thuộc tính được thừa hưởng từ lớp cha?

**Đáp án tham chiếu:** phương thức thiết lập của lớp cha

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `1fd69d649986764e687708288ae27d3a7997d4f4` — text, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/khac/chuong-04-ke-thua-da-hinh/so-tay-bht.md
   - Nội dung: cách mà lớp con truy cập đến các thành phần ở lớp cha (phần này được đảm nhiệm bởi các phạm vi truy xuất do lớp cha chỉ định) mà chỉ ảnh hưởng đến việc các đối tượng bên ngoài có thể truy cập những gì từ lớp con đó. 5. Phương thức thiết lập trong kế thừa ​ Mặc dù một đối tượng của lớp con được thừa hưởng các thuộc tính từ lớp cha, nó không nên trực tiếp khởi tạo dữ liệu cho các thuộc tính đó (trong vài trường hợp thì là không thể luôn). - Ở các ví dụ trên, lớp BulkQuote kế thừa 2 thuộc tính là bookNo và price từ Quote , tuy nhiên bookNo là thành phần private của Quote , kể cả lớp con cũng không truy cập được thuộc tính này, dẫn đến việc BulkQuote không thể trực tiếp gán dữ liệu cho bookNo . …

**Kết quả kiểm tay:** 

**Lý do:** 

### 8. p016 — IT002, văn bản/PDF

**Câu hỏi:** Lập trình hướng đối tượng (OOP) dựa trên những khái niệm cơ bản nào để xây dựng chương trình?

**Đáp án tham chiếu:** Lớp (Class) và Đối tượng (Object)

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `62b8a2bfee50068e98e520d036c75916be8d00cf` — text, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/khac/chuong-01-gioi-thieu-oop/Ch_ng_1_Gi_i_thi_u_v_l_p_tr_nh_h_ng_i_t_ng.md
   - Nội dung: # Chương 1: Giới thiệu về lập trình hướng đối tượng Nguồn: https://handbook.bhtcnpm.com/docs/oop/lythuyet/chuong1 Ban Học tập Khoa CNPM, UIT (handbook.bhtcnpm.com), được dẫn từ trang tin chính thức uit.edu.vn. Lập trình hướng đối tượng Phần I: Lý thuyết lập trình Hướng đối tượng Chương 1: Giới thiệu về lập trình hướng đối tượng Chương 1: Giới thiệu về lập trình hướng đối tượng Lập trình hướng đối tượng (Object Oriented Programming - OOP) là một mô hình lập trình dựa trên khái niệm Lớp (Class) và Đối tượng (Object) . Phương pháp này được sử dụng để cấu trúc một chương trình thành các bản thiết kế đơn giản, tái sử dụng được (thường được gọi là Lớp), và qua đó dựa vào các lớp này để tạo lập các…

**Kết quả kiểm tay:** 

**Lý do:** 

### 9. p052 — IT002, video

**Câu hỏi:** Trong một lớp đối tượng được định nghĩa hoàn chỉnh, điều gì là bắt buộc phải có?

**Đáp án tham chiếu:** hàm get và hàm set

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** dev

**Nguồn vàng:**

1. `fc80952ccec00dd331f5ba3aaac4e5ed64f9ce14` — transcript, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-08-ke-thua-p2/97v6ggMzMSo.vi.vtt, 1244s
   - Nội dung: Đúng rồi, chính xác ha. Lớp sinh viên đại học, sinh viên cao đẳng thì được, bởi vì sinh viên đại học, sinh viên cao đẳng là lớp con, cho nên nó được quyền truy cập đến thành phần protected. Cái đó hồi nãy mình giải thích phạm vi a truy xuất theo chiều dọc. Được chưa? Rồi, như vậy thì bây giờ để truy cập được thì sao? Thì phải thông qua hàm get. Thấy chưa? Do đó là trong một lớp đối tượng thì bữa trước mình nói là gì? Khi mình định nghĩa một cái lớp đối tượng mà hoàn chỉnh thì các thuộc tính của lớp phải có hàm get và hàm set. Còn ở đây mình định nghĩa để giải quyết vấn đề trước mắt thôi, cho nên là các anh chị thấy còn thiếu nhiều ha. Thứ nhất, thiếu Thứ hai, thiếu hàm get. Thứ ba, thiếu hàm…

**Kết quả kiểm tay:** 

**Lý do:** 

### 10. p057 — IT002, video

**Câu hỏi:** Trong C++, việc để lại phạm vi kế thừa mở cho lớp con mang lại lợi ích gì?

**Đáp án tham chiếu:** Cho phép xử lý các trường hợp cụ thể

**Độ khó:** medium  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `19d8075f7271f177a41b3f935b04b0c458be9c8c` — transcript, rag-uit-cntt/IT002--lap-trinh-huong-doi-tuong/video/buoi-08-ke-thua-p1/w7x0NIhCmYg.vi.vtt, 1397s
   - Nội dung: Kiểu kế thừa public là kiểu kế thừa thông dụng nhất là kiểu kế thừa như thế nào? Phạm vi của các thành phần ở lớp cha như thế nào? Thì khi thừa hưởng suốt lớp con nó sẽ có phạm vi y như vậy. Tức là nó không thay đổi. Và đây là kiểu kế thừa thông dụng nhất. Hè và nhiều ngôn ngữ lập trình hướng tượng nó lại không cho phép chúng ta thực hiện khai báo cái phạm vi kế thừa mà nó chỉ hiểu một kiểu thôi đó là cái kiểu thông dụng nhất ha. Ví dụ Java thì khi kế thừa thì không có phạm vi kế thừa. Tức là nó không có hai cái trường hợp này ha. Trường hợp D2 D3 không có. Nó chỉ có một trường hợp đó là D1 thôi. Do đó trong C+ng+ nó cho phép cái này nó rắc rối ha. Đó thì nó cho phép cái này là nằm mục tiêu …

**Kết quả kiểm tay:** 

**Lý do:** 

### 11. p174 — IT003, hình ảnh

**Câu hỏi:** Trong hình, cách biểu diễn đường cong nối giữa hai đỉnh có đặc điểm gì?

**Đáp án tham chiếu:** Đường cong trên cùng

**Độ khó:** medium  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `371da2ea3a8eb59507e040b5168e9df191a8eb99` — image, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/image/chuong-08-do-thi/hinh-01.png
   - Ảnh: `rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/image/chuong-08-do-thi/hinh-01.png`
   - Nội dung: **OCR:** Không có chữ trong hình. **Mô tả hình:** Hình là sơ đồ đồ thị gồm 5 đỉnh (1, 2, 3, 4, 5) được nối bằng các cạnh. Các đỉnh được biểu diễn bằng vòng tròn chứa số, các cạnh là đường thẳng hoặc cong nối giữa các đỉnh. Cụ thể: - Đỉnh 1 nối với 4 (đường thẳng), 3 (đường thẳng), và 2 (đường cong trên cùng). - Đỉnh 2 nối với 1, 3, và 5 (đường thẳng dọc). - Đỉnh 3 nối với 1, 2, và 5 (tam giác giữa 2–3–5). - Đỉnh 4 chỉ nối với 1. - Đỉnh 5 nối với 2 và 3. Đồ thị này không phải là đồ thị đầy đủ, có các chu trình (ví dụ: 2–3–5–2) và một đỉnh treo (4).

**Kết quả kiểm tay:** 

**Lý do:** 

### 12. p182 — IT003, hình ảnh

**Câu hỏi:** Trong hình, hãy chỉ ra bằng chứng nào cho thấy việc duyệt theo DFS có thể không hoàn tất trong trường hợp xấu nhất?

**Đáp án tham chiếu:** Chỉ hoàn tất khi cây tìm kiếm là hữu hạn

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `8addfb95c84183ae12bd149064d715d71e6f8475` — keyframe, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-09/2Yu3UlOIj24.mp4, 4680s
   - Ảnh: `artifacts/frames/cc79269c6181b384/keep/f-01171.jpg`
   - Nội dung: Đúng chưa? Đó. Rồi à so tháng về thời gian thì đối với **OCR chữ trên ảnh:** ``` So sánh, đánh giá Tiêu chí BFS DFS Thời gian (Time complexity) O(b^d) O(b^m) Không gian (Space complexity) O(b^d) O(b x m) Hoàn tất (Complete) Cô Không (Chỉ hoàn tất khi cây tìm kiếm là hữu hạn) Tối ưu (Optimal) Cô (step cost = 1) Không Số đỉnh được sinh ra 1 + b + b² + ... + b^d = (b^(d+1)-1)/(b-1) = O(b^d) 1 + b + b² + ... + b^m = O(b^m) → worst case

**Kết quả kiểm tay:** 

**Lý do:** 

### 13. p201 — IT003, đa nguồn

**Câu hỏi:** Trong ví dụ về cây nhị phân được nhắc đến, điểm H có chiều nào và độ dài bằng bao nhiêu?

**Đáp án tham chiếu:** chiều ngược về, độ dài là 8

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `b61d000eead5fcfb088b3b45a2dd8ea32f74cc5c` — transcript, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-10/ZCTK7g-0Vkg.vi.vtt, 5494s
   - Nội dung: mình ghi lại cái đường đi một chút. Thế không rồi. Ok được rồi. Ghi lại cái đường đi một tí nha các bạn. Đầu tiên là đi từ H nè. Đó đi ngược về nha. H H nằm đây đúng không? H8 và có chiều có cái độ dài là 8 luôn các bạn. Độ dài là 8 là nhỏ nhất đúng không? Rồi H nè H nè H nè. Ok H đây. H8 đây. H8 Ủa từ nãy mình quên ghi chỗ này hả ta? F đúng không? F đi tới G và H đúng không? Quên ghi được H. Ok. Rồi cái này là D mình cũng quên ghi nè. D tới E và F rồi. Ok ha. Rồi bây giờ mình xem nha. H nè đúng không? H nè. H nè. Như vậy H
2. `61f4367328b93a23da959d76d6ba6717a99cdde3` — keyframe, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-10/ZCTK7g-0Vkg.mp4, 2268s
   - Ảnh: `artifacts/frames/86194259b1898dac/keep/f-00568.jpg`
   - Nội dung: không các bạn? Chính thế mạng lên đây được không các bạn? **OCR chữ trên ảnh:** - “Right – Left – Note” - “vẫn là cây nhị phân” - “Click to add” - “Click to add title” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text” - “Click to add text”

**Kết quả kiểm tay:** 

**Lý do:** 

### 14. p191 — IT003, đa nguồn

**Câu hỏi:** Trong thuật toán sắp xếp được sử dụng để xử lý danh sách liên kết, thao tác hoán đổi hai phần tử nào sẽ được thực hiện để xác định phần tử nhỏ nhất?

**Đáp án tham chiếu:** B min và I

**Độ khó:** medium  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `c6e0943ead2f3bc02ffed2e6b568541a8fb2b699` — transcript, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-10/ZCTK7g-0Vkg.vi.vtt, 5997s
   - Nội dung: Được chưa các bạn? Chỗ này y k theo next không á tức là y k theo next khác n đó y = y k theo next ban đầu ha mình đặt lính canh ha b min bằ y đúng chưa b min bằng y sau đó mình sẽ for j b= yên next tức là từ thằng sau thằng y trở đi và mình sẽ tìm gì các bạn tìm thằng gì tìm thằng nhỏ nhất đúng không rồi j b= y ké theo next j khác n j b= j ké theo next ok không các bạn đó bắt đầu tìm nha. Nếu thằng J cái info.name mà nhỏ hơn bfo.name thì mình gán lại B min bằng J. Được chưa các bạn? Gán lại B min bằng J. Rồi như vậy sau lập for này B min chính là thằng nhỏ nhất đúng không? Mình sẽ làm gì? Hoán vị B min và I đây. Hoán vị B min và I. Như vậy mình có hàm mình sẽ dùng cái hàm swap ha. B min cái …
2. `69368082904c2c0a53e87cc129e72def03531e87` — keyframe, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-10/ZCTK7g-0Vkg.mp4, 84s
   - Ảnh: `artifacts/frames/86194259b1898dac/keep/f-00022.jpg`
   - Nội dung: chính bài mình đã học rồi đó. Ok ha. Rồi ok. Câu 1. Dưới đây là nội dung OCR từ ảnh và mô tả ngắn bằng tiếng Việt: --- **Nội dung OCR:** **Câu 1 (1.25 Điểm) Hãy liên kết các đặc trưng của bài toán trên với thuật toán tương ứng ở cột bên phải. Các thuật toán có thể có những đặc trưng giống nhau.** | Đặc trưng | | |---|---| | 1 | Độ phức tạp của thuật toán trong trường hợp xấu nhất là O(logn) | | 2 | Độ phức tạp của thuật toán trong trường hợp trung bình là O(n²) | | 3 | Thuật toán được phân loại là Online Sorting | | 4 | Thuật toán sắp xếp không dựa trên kết quả so sánh giá trị (khóa

**Kết quả kiểm tay:** 

**Lý do:** 

### 15. p147 — IT003, slide

**Câu hỏi:** Hãy mô tả quy trình tính toán vị trí băm cho các mã sinh viên khi thực hiện thao tác thêm vào bảng?

**Đáp án tham chiếu:** Tính toán vị trí băm cho các mã sinh viên

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `4862ad6bd1242785f69d87b881b448c8402f4d15` — text, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/pdf/bht-cnpm/IT003. Cấu trúc dữ liệu và giải thuật/Đáp án đề thi thử/BHTCNPM_DapAnDeThiThuSo2.pdf, trang 18
   - Nội dung: 18 Câu 5: a) Hãy trình bày chi tiết từng bước tính toán vịtrí băm khi hệthống thực hiện thêm (Insert) chỉmục của 5 MSSV ban đầu lần lượt theo thứtự: 25520752, 25520124, 25521006, 25520912, 25521312. Tiến hành vẽbảng trạng thái phân vùng chỉmục cuối cùng của cơ sởdữliệu sau khi đã băm tất cả5 mã này (Bảng gồm 2 hàng: Index và MSSV ). ĐỀTHI THỬ2 Chỉsố 0 1 2 3 4 5 6 7 8 9 MSSV ..0752 ..0124 ..0912 ..1006 ..1312

**Kết quả kiểm tay:** 

**Lý do:** 

### 16. p131 — IT003, slide

**Câu hỏi:** Khi áp dụng thuật toán tìm kiếm theo chiều rộng để tìm tuyến đường từ giao lộ A đến H với số điểm trung gian ít nhất, chuỗi các đỉnh kết quả là gì?

**Đáp án tham chiếu:** A → B → F → H

**Độ khó:** medium  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `c91589cd7aa0547692ae25b97b5f91e1549b7fc3` — text, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/pdf/bht-cnpm/IT003. Cấu trúc dữ liệu và giải thuật/Đáp án đề thi thử/BHTCNPM_DapAnDeThiThuSo2.pdf, trang 21
   - Nội dung: 21 Câu 6: a) Giảsửhệthống cần tìm một tuyến đường từgiao lộA đến giao lộH đểgợi ý lộtrình đi qua ít giao lộtrung gian nhất (không xét đến trọng sốthời gian trên các cạnh). Nếu sửdụng thuật toán tìm kiếm theo chiều rộng (Breadth-First Search, BFS), hãy viết lại đường đi kết quảdưới dạng một chuỗi các đỉnh liên tiếp. ĐỀTHI THỬ2 Đỉnh Đợi A B C D B F C D C E F D D G E F F H G E BFS A →B →F →H

**Kết quả kiểm tay:** 

**Lý do:** 

### 17. p113 — IT003, văn bản/PDF

**Câu hỏi:** Khi nào một cạnh trong đồ thị vô hướng được gọi là cầu?

**Đáp án tham chiếu:** Bỏ cạnh đi sẽ làm tăng số thành phần liên thông

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `9dc697767cd60392a6db6ecbdff971e6475c20aa` — text, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/pdf/chuong-08-do-thi/chuong-8.pdf, trang 9
   - Nội dung: Trong trường hợp đồ thị là không liên thông, nó sẽ rã ra thành một số đồ thị con liên thông không có đỉnh chung. Những đồ thị con liên thông như vậy ta sẽ gọi là các thành phần liên thông của đồ thị. Minh hoạt về một đồ thị vô hướng liên thông Cầu: Cầu là một cạnh mà khi bỏ cạnh đó đi sẽ làm tăng số thành phần liên thông của đồ thị Khớp: Cầu là cạnh mà khi loại nó khỏi đồ thị thì số thành phần liên thông của đồ thị tăng lên Khái niệm cầu và khớp có thể mở rộng sang khái niệm liên thông bên đồ thị có hướng (liên thông mạnh). Các bạn có thể tham khảo thuật toán Tarjan để tìm cầu và khớp của đồ thị tại đây để hiễu rõ hơn về sự liên quan đó 📝 Tham khảo thuật toán đếm số TPLT của đồ thị vô hướng:…

**Kết quả kiểm tay:** 

**Lý do:** 

### 18. p125 — IT003, văn bản/PDF

**Câu hỏi:** Trong quá trình sắp xếp Heap, bước nào thực hiện việc gọi hàm heapify cho tất cả các nút không phải là nút lá?

**Đáp án tham chiếu:** Xây dựng hàm Heap

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `a6fc08a1091f205698beee13c74e52d8694a8d72` — text, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/pdf/chuong-03-sap-xep/chuong-3.pdf, trang 24
   - Nội dung: hàm heapify cho nút con có giá trị lớn nhất. Lưu ý: Để xây dựng hàm Heap ta gọi hàm heapify với mọi nốt không phải là nốt lá: 6.4. Cài đặt thuật toán Heap Sort if (largest != i) { swap(arr[i], arr[largest]); heapify(arr, n, largest); } for (int i = (n/2)-1; i >= 0; i--) { heapify(arr, n, i); } void heapSort(int arr[], int n) { for (int i = n / 2 - 1; i >= 0; i--) { heapify(arr, n, i); } for (int i = n - 1; i >= 0; i--) { swap(arr[0], arr[i]); heapify(arr, i, 0); } }

**Kết quả kiểm tay:** 

**Lý do:** 

### 19. p161 — IT003, video

**Câu hỏi:** Khi muốn chèn phần tử P vào sau phần tử Q trong danh sách, bước đầu tiên cần thực hiện gì?

**Đáp án tham chiếu:** B = P

**Độ khó:** medium  
**Ngoài phạm vi:** không  
**Tập:** test

**Nguồn vàng:**

1. `13f724e3787fa82938304b217c740aca12fa545c` — transcript, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-05/Rlv9_RtqiRw.vi.vtt, 1646s
   - Nội dung: cái hàng SL ha. Rồi cái chỗ này không hiểu các bạn. Giống như cái hàm sh thôi. Thay vì mình thêm vào đầu thì bây giờ mình sẽ thêm vào cuối ha. Ok các bạn có chúng ta không hiểu không Rồi tiếp theo ha. À ví dụ giả sử như đây mình có một cái danh sách đúng không? Mình có thằng B nó là thằng này. Đó. Bây giờ mình muốn thêm một cái nốp P vào cuối thì đầu tiên mình sẽ gán B cái th B next bằng B. Và cái thằng B này nè ban đầu nó sẽ trở vào thằng này đúng không? Và bây giờ thằng B này bắt đầu là thằng cuối nè. Cho nên mình phải gắn lại BT B= B. Ok không các bạn? Ví dụ như vậy rồi. Đó là thêm vào cuối danh sách được Có thêm nó vẫn dễ nha các bạn. Nó chưa khó đó. nó vẫn dễ thôi. Bây giờ mình sẽ đi qu…

**Kết quả kiểm tay:** 

**Lý do:** 

### 20. p148 — IT003, video

**Câu hỏi:** Để biểu diễn đồ thị trong máy tính, hai cách phổ biến nào được đề cập?

**Đáp án tham chiếu:** ma trận kề và danh sách

**Độ khó:** easy  
**Ngoài phạm vi:** không  
**Tập:** dev

**Nguồn vàng:**

1. `708c48a9c70a75829471a439f743481273cf2bd4` — transcript, rag-uit-cntt/IT003--cau-truc-du-lieu-va-giai-thuat/video/buoi-09/2Yu3UlOIj24.vi.vtt, 263s
   - Nội dung: bạn. Đó, cái chuỗi nè. Đây là chuỗi đỉnh nè. A B C Dỉnh nè. Như vậy đây là có năm cái chuỗi đúng không? A này nó là một cái chuỗi nha các bạn. B là một chuỗi, C là một chuỗi, D là một chuỗi. E là một chuỗi. Đó, năm chuỗi và sáu cạnh thì tương ứng sáu cạnh đó ở bên dưới này. Được không các bạn? Ok ha. Như vậy thì dòng đầu tiên chứa hai số V và ơ là số đỉnh và số cạnh. Dòng tiếp theo chứa V chuỗi ha. V chuỗi đó. Đây là danh sách tên đỉnh đó các bạn. Và E dòng tiếp theo thì mỗi dòng chứa hai chuỗi đó hiệu là cái cái gì các bạn? Cái cạnh đi từ chuỗi đầu tiên tới chuỗi thứ hai đúng không? Chuỗi tiếp theo. Đó ví dụ như vậy thì đây chính là một cách để mình biểu diễn đô thị ha. Đó nếu mà cái cái đỉ…

**Kết quả kiểm tay:** 

**Lý do:** 

### 21. p273 — ngoài phạm vi, hình ảnh

**Câu hỏi:** Trong hình 4.2 của bài giảng IT002, hãy mô tả màu sắc cụ thể của đường viền bao quanh hộp thoại "About" khi chương trình đang chạy ở chế độ Fullscreen?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 22. p277 — ngoài phạm vi, hình ảnh

**Câu hỏi:** Trong hình, hãy chỉ ra đoạn mã cụ thể sử dụng phép gán giá trị cho thuộc tính 'age' của đối tượng 'person' ở slide số 45?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 23. p289 — ngoài phạm vi, đa nguồn

**Câu hỏi:** Trong bối cảnh quản lý an ninh mạng cho một hệ thống máy chủ vật lý tại Việt Nam tuân thủ Nghị quyết 10/2018/NQ-CP, làm thế nào để xác định chính xác thời điểm xảy ra sự cố 'trồng mã độc giả' khi không có nhật ký truy xuất (trace log) từ phần mềm giám sát, nhưng lại phát hiện được sự kiện này thông qua phân tích dữ liệu giao dịch tài khoản ngân hàng điện tử và trạng thái kết nối Wi-Fi của thiết bị di động trong cùng một khung giờ?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 24. p286 — ngoài phạm vi, đa nguồn

**Câu hỏi:** Trong bối cảnh quy trình sản xuất thực phẩm thủ công, hãy phân tích cách thức mà các nguyên tắc về vệ sinh an toàn thực phẩm (liên quan đến hóa học và sinh học) và các quy định pháp luật về nhãn hàng hóa (liên quan đến luật kinh tế) sẽ tác động cụ thể đến việc lựa chọn cấu trúc dữ liệu phi hướng đối tượng (như mảng hoặc cây) và các thuật toán sắp xếp (liên quan đến toán học) trong phần mềm quản lý kho của một doanh nghiệp nhỏ, so sánh với cách tiếp cận này trong một hệ thống ngân hàng số quốc tế?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 25. p225 — ngoài phạm vi, slide

**Câu hỏi:** Theo slide, các hàm khởi tạo (initializers) trong cấu trúc dữ liệu C có vai trò gì trong việc xử lý các biến toàn cục chưa được khai báo rõ ràng?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 26. p228 — ngoài phạm vi, slide

**Câu hỏi:** Trong bài giảng giới thiệu về lịch sử phát triển của máy tính, slide nào mô tả sự kiện đầu tiên có con người thực hiện tính toán bằng tay trên một chiếc bàn tính cơ học?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 27. p217 — ngoài phạm vi, văn bản/PDF

**Câu hỏi:** Hãy phân tích các đặc điểm văn hóa và lịch sử của vùng đất Quảng Bình trong văn bản 'Mùa thu Quảng Bình' để xác định nguyên nhân chính khiến sông Hồng Giang trở thành biểu tượng của sự thanh bình?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 28. p209 — ngoài phạm vi, văn bản/PDF

**Câu hỏi:** Trong tài liệu PDF hướng dẫn về quy trình xử lý thủ công giấy tờ hành chính tại cơ quan nhà nước, bước thứ ba của quy trình là gì?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 29. p260 — ngoài phạm vi, video

**Câu hỏi:** Trong môi trường phát triển web hiện đại sử dụng React.js, hãy giải thích cơ chế hoạt động của 'Virtual DOM' và quy trình re-rendering khi trạng thái (state) của một thành phần thay đổi so với quy trình tương tự khi thực thi thủ công trong môi trường Node.js thuần?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

### 30. p255 — ngoài phạm vi, video

**Câu hỏi:** Trong quá trình quản lý vòng đời phần mềm theo mô hình V, các nhà phát triển cần phải thực hiện bước nào trước khi bắt đầu viết mã nguồn?

**Đáp án tham chiếu:** Tôi không tìm thấy thông tin này trong học liệu đã nạp.

**Độ khó:** medium  
**Ngoài phạm vi:** có  
**Tập:** test

**Kết quả kiểm tay:** 

**Lý do:** 

## Tổng hợp

| Mục | Số câu |
|---|---:|
| Số câu trong mẫu | 30 |
| Chấp nhận |  |
| Loại |  |
| Tỷ lệ chấp nhận |  |

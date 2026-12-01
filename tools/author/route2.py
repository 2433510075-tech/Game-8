# -*- coding: utf-8 -*-
from builder import Route, save
O = Route.O
CH = {
    "dung": {"name": "Anh Dũng", "role": "Chuyên viên cấp cao", "color": [96, 128, 176]},
    "lan": {"name": "Chị Lan", "role": "Trưởng nhóm Phân tích", "color": [214, 102, 120]},
    "boss": {"name": "Giám đốc Tuấn", "role": "Giám đốc kinh doanh", "color": [150, 120, 90]},
}
r = Route("cong_lao_bi_nhan_ho", "Công lao bị nhận hộ",
          "Minh làm gần hết bảng phân tích khách hàng rời bỏ, nhưng anh Dũng lại trình bày như thành quả của mình. Giữ bình tĩnh, nói đúng chỗ và bảo vệ công sức một cách chuyên nghiệp.", CH)

r.S("meeting", "10:00", {"dung": "left", "boss": "right"})
r.L(None, "Thứ Tư, 10 giờ. Minh đã thức hai đêm để dựng bảng phân tích khách hàng rời bỏ. Hôm nay anh Dũng trình bày kết quả trước giám đốc Tuấn.", id="start")
r.L("dung", "Phần phân tích này là kết quả tuần qua của anh. Anh nhận thấy tỉ lệ rời bỏ tăng mạnh ở nhóm khách mới.", "smile")
r.L(None, "Minh ngồi cuối bàn. Toàn bộ biểu đồ trên màn hình là do Minh làm, và tên Minh không được nhắc đến.")
r.CH("Anh Dũng trình bày công việc của Minh như của mình, ngay trước mặt giám đốc. Minh làm gì?", [
    O('Đợi anh Dũng nói xong, Minh nhẹ nhàng bổ sung: "Em xin bổ sung phần phân khúc khách mới em đã làm cùng anh Dũng, nếu giám đốc cần em giải thích chi tiết hơn ạ."',
      {"empathy": 3, "professionalism": 10, "trust": 6}, {"spoke_up": True},
      "Bổ sung đúng lúc, giọng trung tính, không buộc tội giúp bạn có mặt trong công việc mà không làm anh Dũng mất mặt.",
      "after1"),
    O("Ngồi im, chỉ cười gượng.",
      {"professionalism": -4, "trust": -2}, {"silent": True},
      "Im lặng giữ được bầu không khí, nhưng giám đốc sẽ không biết ai đứng sau công việc. Một câu bổ sung nhẹ nhàng là đủ để lộ đóng góp của bạn.",
      "after1"),
    O('Ngắt lời: "Anh Dũng, phần này em làm chứ có phải anh đâu!"',
      {"empathy": -10, "professionalism": -12, "trust": -4}, {"outburst": True},
      "Bảo vệ công sức là chính đáng, nhưng ngắt lời công khai làm cuộc họp căng thẳng và bạn thành người gây chuyện. Hãy trao đổi riêng hoặc bổ sung bình tĩnh.",
      "after1"),
], id="c1")
r.L("boss", "Ừ, phân tích tốt. Hai người ở lại một chút, tôi cần hỏi thêm.", id="after1")
r.S("office", "11:30", {"dung": "center"})
r.L(None, "Sau cuộc họp, anh Dũng quay lại bàn làm việc. Minh biết đây là lúc nên nói chuyện với anh.", id="talk_intro")
r.CH("Minh muốn nói chuyện với anh Dũng về chuyện vừa rồi. Minh chọn cách nào?", [
    O('Hẹn riêng: "Anh Dũng, em muốn trao đổi chút về buổi họp. Em thấy phần phân tích em làm chưa được nhắc tên, lần sau mình thống nhất cách giới thiệu đóng góp được không anh?"',
      {"empathy": 4, "professionalism": 10, "trust": 8}, {"talked_direct": True},
      "Nói trực tiếp, nêu sự việc thay vì phán xét và đề nghị cách làm cho lần sau giúp vấn đề được giải quyết mà vẫn giữ quan hệ.",
      "dung_react"),
    O('Nhắn cho Mai kể lể: "Anh Dũng lại nhận công của mình, chán thật."',
      {"empathy": -2, "professionalism": -9, "trust": -6}, {"complained_peer": True},
      "Giải tỏa với đồng nghiệp là dễ hiểu, nhưng chuyện dễ lan đến tai anh Dũng và bạn mất cơ hội nói thẳng với người trong cuộc.",
      "dung_react"),
    O('Gửi anh Dũng email gay gắt, đồng gửi cả nhóm: "Anh cần ghi rõ ai làm phần nào."',
      {"empathy": -10, "professionalism": -12, "trust": -8}, {"public_mail": True},
      "Gửi cả nhóm biến góp ý thành cuộc đối đầu công khai. Hãy bắt đầu bằng một cuộc trao đổi riêng.",
      "dung_react"),
], id="c2")
r.BR([({"flags": {"talked_direct": True}}, "dung_ok"), ({"flags": {"public_mail": True}}, "dung_cold")], "dung_vague", id="dung_react")
r.L("dung", "Ừ, anh xin lỗi, anh quên nhắc tên em. Lần sau anh sẽ ghi rõ ai làm phần nào.", "smile", id="dung_ok", next="lan_scene")
r.L("dung", "Mới nói gì đó thì cả nhóm biết hết rồi. Em làm vậy anh khó chịu lắm.", "angry", id="dung_cold", next="lan_scene")
r.L("dung", "Anh không rõ chuyện gì, nhưng thôi cũng được.", "neutral", id="dung_vague", next="lan_scene")
r.S("office", "16:00", {"lan": "center"})
r.L("lan", "Minh, chị nghe giám đốc hỏi ai làm phần phân khúc khách mới. Chị muốn nghe từ em: chuyện là thế nào?", "neutral", id="lan_scene")
r.CH("Chị Lan hỏi thẳng về việc ai thực sự làm bảng phân tích. Minh trả lời thế nào?", [
    O('"Em trình bày sự việc để chị nắm: em làm phần phân khúc và biểu đồ, có lịch sử file chung làm bằng chứng. Em đã trao đổi với anh Dũng để thống nhất cách ghi tên lần sau."',
      {"empathy": 2, "professionalism": 10, "trust": 8}, {"reported_facts": True},
      "Nêu dữ kiện, bằng chứng và điều đã làm giúp quản lý có đủ thông tin mà không biến thành lời buộc tội.",
      "ending_branch"),
    O('"Em không biết ạ, chị hỏi anh Dũng đi."',
      {"professionalism": -6, "trust": -6}, {"evaded": True},
      "Né tránh khiến quản lý mất thông tin cần thiết, và bạn bỏ lỡ cơ hội để đóng góp được ghi nhận.",
      "ending_branch"),
    O('"Anh Dũng toàn nhận công của em, cả nhóm ai cũng biết. Anh ấy không đáng làm trưởng dự án."',
      {"empathy": -8, "professionalism": -10, "trust": -8}, {"accused": True},
      "Khái quát và công kích cá nhân làm câu chuyện mất sức nặng. Hãy chỉ nêu sự việc cụ thể và bằng chứng.",
      "ending_branch"),
], id="c3")
r.BR([
    ({"flags": {"public_mail": True, "accused": True}}, "end_d_1"),
    ({"flags": {"outburst": True, "accused": True}}, "end_d_1"),
    ({"flags": {"outburst": True, "public_mail": True}}, "end_d_1"),
    ({"flags": {"accused": True}}, "end_c_1"),
    ({"flags": {"public_mail": True}}, "end_c_1"),
    ({"flags": {"outburst": True}}, "end_c_1"),
    ({"flags": {"talked_direct": True, "reported_facts": True}, "stats": {"trust": [">=", 62], "professionalism": [">=", 68]}}, "end_a_1"),
], "end_b_1", id="ending_branch")
r.S("office", "Hôm sau", {"lan": "center", "dung": "right"})
r.L("lan", "Từ nay mọi báo cáo sẽ ghi rõ người thực hiện từng phần. Minh làm tốt, và em xử lý chuyện này rất chín chắn.", "smile", id="end_a_1")
r.L("dung", "Anh xin lỗi vì chuyện hôm qua. Lần tới cho em trình bày phần của em nhé.", "smile")
r.END("Công lao được ghi nhận", "A", "Bạn bổ sung đúng lúc, nói thẳng với người trong cuộc và báo cáo bằng dữ kiện. Công sức được ghi nhận và quan hệ với anh Dũng thậm chí tốt hơn.", id="end_a")
r.L("lan", "Chị đã hiểu chuyện. Lần sau em nói sớm và rõ hơn nhé, để chị bảo vệ đóng góp của em kịp thời.", id="end_b_1")
r.END("Được ghi nhận một phần", "B", "Chuyện được giải quyết ở mức chấp nhận được, nhưng có bước im lặng hoặc né tránh nên đóng góp của bạn chỉ được ghi nhận một phần.", id="end_b")
r.L("lan", "Chị không nghi ngờ em làm việc tốt, nhưng cách em xử lý khiến không khí nhóm căng lên. Mình cần rút kinh nghiệm.", "worried", id="end_c_1")
r.END("Đúng nhưng chưa khéo", "C", "Bạn có lý về sự việc nhưng cách phản ứng khiến quan hệ trong nhóm căng thẳng và nhiều người chú ý đến thái độ hơn là đóng góp của bạn.", id="end_c")
r.L("lan", "Anh Dũng và em đều là người của chị. Chị rất thất vọng vì cả hai bị kéo vào chuyện này, và người bị nhắc đến nhiều nhất lại là em.", "angry", id="end_d_1")
r.L(None, "Minh nhìn ra cửa sổ. Công sức của mình có thật, nhưng cách mình bảo vệ nó đã làm mọi người quên mất điều đó.")
r.END("Thắng lý nhưng mất lòng", "D", "Phản ứng gay gắt công khai và công kích cá nhân khiến bạn mất cả sự đồng cảm của nhóm lẫn niềm tin của chị Lan, dù đóng góp của bạn là có thật.", id="end_d")
save(r.build("start"), "scenarios/02_cong_lao_bi_nhan_ho.json")
print("route2 ok")

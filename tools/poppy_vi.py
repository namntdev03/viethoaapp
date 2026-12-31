# -*- coding: utf-8 -*-
"""Poppy Playtime (Chapter 1 + launcher): Vietnamese text, keyed by the English source string.

Names stay as they are (Poppy, Huggy, Playtime Co., Leith Pierre, Rich, Avery, Stella, GrabPack, The Prototype,
chapter titles). "Repair" and "Escape" stay English: the player has to type them into the broken kiosk."""

# menus, settings, prompts, story (Game.locres)
UI = {
    "PLAY": "CHƠI", "MERCH": "ĐỒ LƯU NIỆM", "QUIT": "THOÁT", "SETTINGS": "CÀI ĐẶT", "NEW GAME": "CHƠI MỚI",
    "LOAD GAME": "TẢI GAME", "MAIN MENU": "MENU CHÍNH", "CANCEL": "HỦY", "YES": "CÓ", "YEsS": "CÓ", "SKIP": "BỎ QUA",
    "Hold Any Button to Skip": "Giữ nút bất kỳ để bỏ qua",
    "Begin Game": "Bắt đầu", "Loading": "Đang tải",
    "Continue": "Tiếp tục", "Controls": "Điều khiển", "Items": "Vật phẩm", "ITEM": "VẬT PHẨM", "Objetos": "Vật phẩm",
    "Load Game": "Tải game", "Objectives": "Mục tiêu", "Quit Game": "Thoát game", "Reload": "Tải lại",
    "Settings": "Cài đặt", "Title Screen": "Màn hình chính",
    "LOAD LAST \r\nCHECKPOINT?": "TẢI ĐIỂM LƯU\r\nGẦN NHẤT?",
    "Changes of game language can only be made from the main menu.": "Chỉ có thể đổi ngôn ngữ từ menu chính.",
    "Restarting is required to apply game languange changes.": "Cần khởi động lại để áp dụng ngôn ngữ mới.",
    # settings
    "Ambience": "Âm môi trường", "Ambiental Occlusion": "Che khuất môi trường", "Anti-Aliasing": "Khử răng cưa",
    "Apply": "Áp dụng", "Basic": "Cơ bản", "Best": "Tốt nhất", "Better": "Khá", "Bloom": "Lóa sáng",
    "Borderless": "Không viền", "Brightness": "Độ sáng", "Defaults": "Mặc định", "Dialogue": "Lời thoại",
    "Draw-Distance": "Tầm nhìn xa", "Effects": "Hiệu ứng", "Essential": "Tối thiểu", "Fullscreen": "Toàn màn hình",
    "Game": "Trò chơi", "Graphics": "Đồ họa", "Language": "Ngôn ngữ", "Low": "Thấp",
    "Motion Blur": "Nhòe chuyển động", "Mouse Speed": "Tốc độ chuột", "Music": "Nhạc",
    "Post-Processing": "Hậu kỳ", "Resolution": "Độ phân giải", "Screen": "Màn hình", "Shadows": "Bóng đổ",
    "Sound": "Âm thanh", "Subtitles": "Phụ đề", "Textures": "Họa tiết", "Windowed": "Cửa sổ",
    # controls
    "Move - WASD": "Di chuyển - WASD", "Jump - Space": "Nhảy - Space", "Run - Shift": "Chạy - Shift",
    "Crouch - Ctrl": "Cúi người - Ctrl", "Pause - Esc/Tab": "Tạm dừng - Esc/Tab",
    "Interact/Open Doors/Pick Up Items - E": "Tương tác/Mở cửa/Nhặt đồ - E",
    "Fire Left Hand - Left Click": "Bắn tay trái - Chuột trái",
    "Fire Right Hand - Right Click": "Bắn tay phải - Chuột phải",
    # prompts in the factory
    'Press "E"': 'Nhấn "E"', "Press Buttons": "Nhấn các nút", "Use Buttons": "Dùng các nút",
    'Press "Left Mouse Button"': 'Nhấn "Chuột trái"', "Fire When Equipped": "Bắn sau khi đã trang bị",
    "Open": "Mở", "TV's": "TV",
    "Press E<br>to<br>Open Doors": "Nhấn E<br>để<br>mở cửa",
    "Press E<br>to<br>Pickup Items": "Nhấn E<br>để<br>nhặt đồ",
    "Press Esc<br>to<br>Pause": "Nhấn Esc<br>để<br>tạm dừng",
    "Conduit": "Cột dẫn điện", "Divert Power": "Chuyển hướng dòng điện", "Grab Coil": "Nắm cuộn dây",
    "Touch Cable": "Chạm dây cáp", "Grab then Hold": "Nắm rồi giữ", "Pull Open": "Kéo để mở",
    "Complete Circuit": "Nối kín mạch điện", "Grab": "Nắm",
    "Find a key card to access the factory.": "Tìm thẻ từ để vào nhà máy.",
    "Simon Key": "Chìa khóa Simon", "Simon Power Key": "Chìa khóa nguồn Simon",
    "Needs Power": "CẦN ĐIỆN", "Power On": "ĐÃ CÓ ĐIỆN",
    # GrabPack kiosk
    "Exit": "Thoát",
    "Upgrade and Cosmetic Terminal": "Trạm nâng cấp và trang trí",
    "Everything You Need Right At Your Fingertips!": "Mọi thứ bạn cần, ngay trong tầm tay!",
    'ERROR:  System DIagnostics initiated, Type "Repair" in field below to run System Self Repair for this Kiosk':
        'LỖI:  Đã chạy chẩn đoán hệ thống. Gõ "Repair" vào ô bên dưới để quầy máy này tự sửa lỗi',
    "Symptom Diagnosted:  Error in Handle Override (GrabPack Kiosk)":
        "Triệu chứng:  Lỗi ghi đè điều khiển tay cầm (Quầy GrabPack)",
    "System Diagnostic NSOF 1984": "Chẩn đoán hệ thống NSOF 1984",
    'Type "Escape" to exit computer terminal': 'Gõ "Escape" để thoát khỏi máy tính',
    # story and ending
    "You are a ex-employee of Playtime Co.\r\n10 years ago, Playtime was the king of the toy manufacturing industry. "
    "\r\nOne morning, feeling ill, you decided to take a sick day.\r\nThe next morning when you showed up for work, "
    "military vehicles guarded the outside of the building.\r\nApparently while you were out sick, every single "
    "person inside of the factory vanished into thin air.\r\nNow, 10 years later, you're returning for a visit...":
        "Bạn từng là nhân viên của Playtime Co.\r\n10 năm trước, Playtime là ông vua của ngành sản xuất đồ chơi. "
        "\r\nMột buổi sáng, thấy trong người không khỏe, bạn quyết định xin nghỉ ốm.\r\nSáng hôm sau khi đến chỗ làm, "
        "xe quân sự đã canh gác bên ngoài tòa nhà.\r\nHóa ra trong lúc bạn nghỉ ốm, tất cả mọi người bên trong "
        "nhà máy đã biến mất không dấu vết.\r\nGiờ đây, 10 năm sau, bạn quay lại thăm nơi này...",
    "POPPY: You opened my case.": "POPPY: Cậu đã mở tủ kính của tớ.",
    "Thanks For Playing!": "Cảm ơn bạn đã chơi!",
    "Que horas são? Hora de jogar!": "Mấy giờ rồi? Giờ chơi thôi!",
}

# Lines whose translation depends on where they sit (locres key -> Vietnamese). The settings screen writes its
# second language label as two lines, "Game" above "Language": Vietnamese puts the words the other way round.
BY_KEY = {
    "3F634BB4458B6A10547FF79CC67BF9C0": "Ngôn ngữ",
    "FA6D22AB42A7A716EC9C829968E500EC": "trò chơi",
}

# Lines kept as they are on purpose (typed commands, names, symbols)
KEEP = {"Repair", "Escape", "Grab Pack", "FOV", "FPS", "V-Sync", "E >>>", ">>>", "<-", "X", "0", "0000", "A", "B",
        "G", "R", "a", "to"}

# the Tab objective menu (its own array, not in the locres)
OBJECTIVES = {
    "MOVER - WASD": "DI CHUYỂN - WASD", "JUMP - SPACE": "NHẢY - SPACE", "RUN - SHIFT": "CHẠY - SHIFT",
    "CROUCH - CTRL": "CÚI NGƯỜI - CTRL", "PAUSE - ESC/TAB": "TẠM DỪNG - ESC/TAB", "INTERACT - E": "TƯƠNG TÁC - E",
    "FIRE LEFT HAND - LEFT CLICK": "BẮN TAY TRÁI - CHUỘT TRÁI",
    "FIRE RIGHT HAND - RIGHT CLICK": "BẮN TAY PHẢI - CHUỘT PHẢI",
}

# other widget labels: (asset, export, property path) -> (english, vietnamese)
LABELS = {
    "Playtime Tokens: ": "Xu Playtime: ",
    "English": "Tiếng Việt",          # the language drop-down in Settings
}

# subtitles, in order, per tape
LEITH = [
    "Xin chào, tôi là Leith Pierre, và tôi là",
    "Giám đốc Đổi mới tại nhà máy đồ chơi Playtime Co.",
    "Nếu bạn đang xem đoạn này, tức là bạn đang đột nhập trái phép.",
    "Phải, chúng tôi cho đoạn băng nhỏ này phát lặp đi lặp lại",
    "mỗi khi nhà máy đóng cửa cuối ngày.",
    "Vậy nên, kẻ đột nhập, nói trước để bạn biết...",
    "Dù chúng tôi tự hào trước hết về",
    "đồ chơi chất lượng cao và dịch vụ chăm sóc trẻ tuyệt vời,",
    "chúng tôi cũng tự hào về hệ thống an ninh của mình.",
    "Chẳng hạn, cơ sở này đầy rẫy cảm biến chuyển động ẩn,",
    "một khi bị kích hoạt, chúng sẽ bật",
    "còi báo động của nhà máy và liên lạc thẳng với nhà chức trách.",
    "Và... đó mới chỉ là một trong những phần hiền lành hơn đấy.",
    "Không tiết lộ trước đâu!",
    "Vậy là tôi đã cảnh báo rồi. Quay đầu vẫn chưa muộn.",
    "Tôi chỉ mong bạn chắc rằng việc mình đang làm là đáng giá.",
]
AVERY = [
    "AVERY: Trời ạ, Rich, họ để mấy thùng Huggy ở đâu vậy?",
    "RICH: *cười khẩy* Không biết, tôi chịu.",
    "Nhớ lần cuối đội bảo trì rà soát chỗ này là khi nào không?",
    "AVERY: Không.",
    "RICH: Đấy, trong cái công ty ngớ ngẩn này",
    "chẳng ai biết mình đang làm gì cả.",
    "Ôi, thề luôn, chẳng thấy thùng nào nằm đúng chỗ từ khi họ",
    "bắt đầu nhét đầy kho bằng đống đồ cho trại mồ côi.",
    "AVERY: Ừ...",
    "RICH: Tôi hiểu, chương trình đó hay, hợp hình ảnh công ty, nhưng *thở dài*",
    "Khó mà vui cho được khi bên sản xuất cứ",
    "ĐÈ ĐẦU CƯỠI CỔ ta vì không tìm ra mấy thùng Huggy chết tiệt!",
    "AVERY: Rich...",
    "RICH: *Thở dài* Cậu nói đúng, cậu nói đúng.",
    "Là... là vì bọn trẻ mồ côi... Tôi chỉ ước số thùng ít đi.",
    "Ít hơn chút thì còn khả dĩ chịu được.",
    "Mà... mà có từ đó thật không? Khả dĩ?",
]
STELLA = [
    "NGƯỜI PHỎNG VẤN: Vậy, Stella, điều gì khiến bạn muốn làm việc",
    "tại nhà máy Playtime Co.?",
    "STELLA: Hồi nhỏ, được chơi đồ chơi thật kỳ diệu.",
    "Từ sàn phòng ngủ, mình có thể đến bất cứ đâu trên thế giới.",
    "Cảm giác đó tuyệt lắm.",
    "Và... được làm việc ở một nhà máy đồ chơi...",
    "nơi có thể mang đến cho trẻ em trải nghiệm y như thế...",
    "Cảm giác đó cũng tuyệt lắm!",
    "Nhưng đôi khi...",
    "...mình thật sự, thật sự ước được quay trở lại.",
    "Ý mình là quay lại làm trẻ con.",
    "Mà lạ lắm, vì... người lớn chỉ là trẻ con, nhưng già hơn.",
    "Mình không nghĩ có ai thật sự thấy mình là người lớn đâu?",
    "Chỉ có cơ thể cứ già đi... rồi già đi...",
    "...rồi bạn chết.",
    "Bụp! *Cười*",
    "Cơ thể con người đâu thể trẻ mãi.",
    "Nhưng có chuyện này! Như mấy loài cây có thể",
    "vẫn sống dù già hơn con người rất nhiều. Ý mình là...",
    "Người thọ nhất từ trước đến nay VẪN trẻ hơn chúng!",
    "Nên chắc ai cũng luôn trẻ, nếu so với một thứ gì đó...",
    "...Đúng không?",
    "NGƯỜI PHỎNG VẤN: Được rồi... tôi nghĩ ta đang hơi lạc đề...",
]
SCIENTIST = [
    'Nhật ký cuối. Liên quan đến: 1-0-0-6. "The Prototype."',
    "Phối hợp và hợp tác rõ ràng nằm trong khả năng của hắn,",
    "cũng như của mọi vật thí nghiệm khác cùng loại.",
    "Dù hắn vẫn mất tích, chuyện hôm nay chắc chắn",
    "có liên quan đến hắn.",
    "Sự vắng mặt của hắn là một lỗ hổng trong quy trình khoa học,",
    "lẽ ra trong mọi trường hợp đều không được bỏ sót.",
    "Vì thế tôi ghi lại nhật ký này:",
    "Để sai lầm đó không lặp lại lần thứ hai.",
    "(Tiếng la hét và đập phá phía sau) Mọi thí nghiệm sau này",
    "cần được nhốt giữ và tiêu hủy ở một nơi an toàn.",
    "Tôi không lo cho mình. Chỉ cần một đột phá là tôi sẽ trở lại.",
    "Ta phải tiến lên vì khoa học, dù những kẻ",
    "thấp kém hơn ta có hiểu hay không! Kết thúc-",
]
POPPY_AD = [
    "Bạn sắp được thấy con búp bê kỳ diệu nhất từng được tạo ra.",
    "Tên cô bé là Poppy, búp bê đầu tiên thật sự thông minh",
    "trên thế giới.",
    "Các bé gái có thể nói chuyện với cô, và Poppy sẽ trả lời.",
    "Cô là búp bê đầu tiên thật sự có thể",
    "trò chuyện với trẻ em.",
    "Khó tin ư?",
    "Cứ xem đi.",
    "Poppy Playtime!",
    "Poppy đáng yêu như một bé gái thật, và nói chuyện cũng y hệt.",
    "POPPY: Chào cậu, tớ là Poppy! Tớ yêu cậu.",
    "POPPY: Cậu giúp tớ đánh bóng giày được không?",
    "Ồ, tất nhiên rồi, Poppy!",
    "Y như bé gái thật, Poppy lúc nào cũng muốn mình thật xinh.",
    "POPPY: Hoàn hảo! Cảm ơn cậu.",
    "Tóc cô bé rất chắc, chải cũng không rụng,",
    "và thơm y như hoa anh túc (poppy).",
    "Cậu còn muốn nói gì nữa không, Poppy?",
    "POPPY: Tớ là một cô bé thật... giống như cậu vậy.",
    "Mấy giờ rồi? Giờ chơi thôi!",
    "Và nếu bạn từng muốn xem những món đồ chơi được yêu thích nhất",
    "cả nước được làm ra như thế nào...",
    "Playtime Co. nay mở tour tham quan nhà máy, chỉ $2.99 một người.",
    "Trọn một giờ trong nhà máy đồ chơi kỳ diệu nhất Trái Đất.",
    "Còn chờ gì nữa? Đến thăm nhà máy ngay!",
    "Chúng ta không thể-",
]

# (asset file, array property) -> translated lines
TAPES = {
    ("TV_LoreBP", "Leith Pierre(Entrance Subtitles)"): LEITH,
    ("TV_LoreBP", "Rich Avery (Storage Subtitles)"): AVERY,
    ("TV_LoreBP", "Stella Interview (Machine Room Subtitle)"): STELLA,
    ("TV_LoreBP", "Scientist (Bridge Area)"): SCIENTIST,
    ("PlayMenu", "Intro"): POPPY_AD,
}

LAUNCHER = {
    "EXIT": "THOÁT",
    "SELECT CHAPTER": "CHỌN CHƯƠNG",
    'CHAPTER 1\r\n"A TIGHT SQUEEZE"': 'CHƯƠNG 1\r\n"A TIGHT SQUEEZE"',
    'CHAPTER 2\r\n"FLY IN A WEB"': 'CHƯƠNG 2\r\n"FLY IN A WEB"',
    'CHAPTER 3\r\n"DEEP SLEEP"': 'CHƯƠNG 3\r\n"DEEP SLEEP"',
    'CHAPTER 4\r\n"SAFE HAVEN"': 'CHƯƠNG 4\r\n"SAFE HAVEN"',
    'CHAPTER 5\r\n"BROKEN THINGS"': 'CHƯƠNG 5\r\n"BROKEN THINGS"',
}

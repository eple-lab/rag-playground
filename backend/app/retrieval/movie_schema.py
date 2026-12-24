"""
무엇: 영화 그래프 전용 규칙
하는 일: 관계 종류, 버릴 이름, 질문에서 관계를 알아채는 단어를 모은다
근거: 노트북 셀 62·84·106. 자료를 바꾸면 이 파일을 새로 만든다(D-0013)
이력: 2026-12-24 처음 만듦
"""
RELATIONS = [
    ("Person", "DIRECTED", "Film"),
    ("Person", "ACTED_IN", "Film"),
    ("Film", "HAS_GENRE", "Genre"),
    ("Film", "HAS_THEME", "Theme"),
    ("Film", "SET_IN", "Location"),
    ("Film", "WON_AWARD", "Award"),
    ("Person", "WON_AWARD", "Award"),
    ("Film", "PRODUCED_OR_DISTRIBUTED_BY", "Organization"),
]
TAIL_TYPE = {r: t for _, r, t in RELATIONS}
HEAD_TYPES = {r: {h for h, r2, _ in RELATIONS if r2 == r} for _, r, _ in RELATIONS}

# 고유명사(entity)와 보통명사(attr)는 이름이 같아도 합치지 않는다. 예: 영화 《괴물》과 장르 '괴물'
FAMILY = {"Film": "entity", "Person": "entity", "Organization": "entity", "Award": "entity",
          "Genre": "attr", "Theme": "attr", "Location": "attr"}

GENERIC_NAMES = {"영화", "감독", "배우", "작품", "수상", "출연", "장르", "사람", "영화제",
                 "한국", "대한민국", "한국 영화", "영화감독", "주연", "조연", "제작사", "배급사"}

# 추천처럼 다른 노드로 건너가야 하는 질문의 표현
PATH_HINTS = ["추천", "비슷한", "다른 작품", "다른 영화", "함께", "같은", "출연한 배우의", "감독이 만든", "왜 비슷"]

# 글자 포함 여부로 찾으므로 "세상을"의 "상을"도 걸린다. 원본과 같게 둔다(조사 문서 N-4)
RELATION_HINTS = {
    "DIRECTED": ["감독", "연출", "만든"],
    "ACTED_IN": ["출연", "배우", "나온", "역을", "캐스팅"],
    "WON_AWARD": ["수상", "상을 받", "받은 작품", "영화제", "시상식", "상을"],
    "HAS_GENRE": ["장르", "스릴러", "코미디", "미스터리", "액션", "공포", "멜로"],
    "HAS_THEME": ["소재", "주제", "다룬"],
    "SET_IN": ["배경", "무대"],
    "PRODUCED_OR_DISTRIBUTED_BY": ["배급", "제작사", "제작한", "만든 회사"],
}

# 화면에 보여 줄 이름
TYPE_LABELS = {"Film": "영화", "Person": "인물", "Organization": "회사", "Award": "시상식"}
RELATION_LABELS = {"DIRECTED": "연출", "ACTED_IN": "출연", "HAS_GENRE": "장르", "HAS_THEME": "소재", "SET_IN": "배경",
                   "WON_AWARD": "수상", "PRODUCED_OR_DISTRIBUTED_BY": "제작·배급"}

RECOMMEND_RELATIONS = {"DIRECTED", "ACTED_IN", "HAS_GENRE", "HAS_THEME", "SET_IN", "WON_AWARD"}
RECOMMEND_TYPE = "Film"

import os, hashlib, hmac, secrets, base64
from datetime import datetime
import streamlit as st
from sqlalchemy import create_engine, String, Integer, DateTime, ForeignKey, Text, select, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

st.set_page_config(page_title="PeerRelay | Student Skill Exchange", page_icon="🔁", layout="wide", initial_sidebar_state="expanded")

class Base(DeclarativeBase):
    pass

class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    university: Mapped[str] = mapped_column(String(180), default="")
    bio: Mapped[str] = mapped_column(Text, default="")
    avatar_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    skills: Mapped[list["Skill"]] = relationship(back_populates="student", cascade="all, delete-orphan")

class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # offer or want
    student: Mapped[Student] = relationship(back_populates="skills")

class Exchange(Base):
    __tablename__ = "exchanges"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    receiver_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    skill_from_receiver: Mapped[str] = mapped_column(String(100))
    skill_from_sender: Mapped[str] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="Pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SavedStudent(Base):
    __tablename__ = "saved_students"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    saved_student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exchange_id: Mapped[int] = mapped_column(ForeignKey("exchanges.id"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    receiver_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SessionPlan(Base):
    __tablename__ = "session_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exchange_id: Mapped[int] = mapped_column(ForeignKey("exchanges.id"), index=True)
    proposer_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime)
    mode: Mapped[str] = mapped_column(String(30), default="Online")
    location: Mapped[str] = mapped_column(String(220), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="Proposed")

class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exchange_id: Mapped[int] = mapped_column(ForeignKey("exchanges.id"), index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    reviewee_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    title: Mapped[str] = mapped_column(String(140))
    body: Mapped[str] = mapped_column(Text, default="")
    is_read: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

def get_database():
    url = os.getenv("DATABASE_URL")
    if not url:
        try:
            url = st.secrets.get("DATABASE_URL")
        except Exception:
            url = None
    if url:
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return create_engine(url, pool_pre_ping=True, pool_recycle=300)
    return create_engine("sqlite:///skillswap.db", connect_args={"check_same_thread": False})

@st.cache_resource
def setup_database_v2():
    engine = get_database()

    # Create every table registered in this version of the application.
    Base.metadata.create_all(engine)

    # Explicit PostgreSQL-safe, additive table bootstrap. This also repairs databases
    # where an earlier deployment created the original tables but skipped newer ones.
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS notifications (
                id SERIAL PRIMARY KEY,
                recipient_id INTEGER NOT NULL REFERENCES students(id),
                title VARCHAR(140) NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                is_read BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP
            )
        """))
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS saved_students (
                id SERIAL PRIMARY KEY,
                student_id INTEGER NOT NULL REFERENCES students(id),
                saved_student_id INTEGER NOT NULL REFERENCES students(id),
                created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_saved_student_pair UNIQUE (student_id, saved_student_id)
            )
        """))
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS messages (
                id SERIAL PRIMARY KEY,
                exchange_id INTEGER NOT NULL REFERENCES exchanges(id),
                sender_id INTEGER NOT NULL REFERENCES students(id),
                receiver_id INTEGER NOT NULL REFERENCES students(id),
                body TEXT NOT NULL,
                created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP
            )
        """))
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS session_plans (
                id SERIAL PRIMARY KEY,
                exchange_id INTEGER NOT NULL REFERENCES exchanges(id),
                proposer_id INTEGER NOT NULL REFERENCES students(id),
                scheduled_for TIMESTAMP WITHOUT TIME ZONE NOT NULL,
                mode VARCHAR(30) NOT NULL DEFAULT 'Online',
                location VARCHAR(220) NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                status VARCHAR(20) NOT NULL DEFAULT 'Proposed'
            )
        """))
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS reviews (
                id SERIAL PRIMARY KEY,
                exchange_id INTEGER NOT NULL REFERENCES exchanges(id),
                reviewer_id INTEGER NOT NULL REFERENCES students(id),
                reviewee_id INTEGER NOT NULL REFERENCES students(id),
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                comment TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_review_per_exchange UNIQUE (exchange_id, reviewer_id)
            )
        """))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_notifications_recipient_id ON notifications (recipient_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_saved_students_student_id ON saved_students (student_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_messages_exchange_id ON messages (exchange_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_session_plans_exchange_id ON session_plans (exchange_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_reviews_reviewee_id ON reviews (reviewee_id)"))

        # Additive migration for older student tables.
        existing_columns = {column["name"] for column in inspect(engine).get_columns("students")}
        required_student_columns = {
            "university": "VARCHAR(180) NOT NULL DEFAULT ''",
            "bio": "TEXT NOT NULL DEFAULT ''",
            "avatar_data": "TEXT",
            "password_hash": "VARCHAR(255)",
            "created_at": "TIMESTAMP",
        }
        for column_name, sql_type in required_student_columns.items():
            if column_name not in existing_columns:
                connection.execute(text(f'ALTER TABLE students ADD COLUMN "{column_name}" {sql_type}'))

    return sessionmaker(bind=engine, expire_on_commit=False)

SessionLocal = setup_database_v2()

def notify(db, recipient_id, title, body=''):
    db.add(Notification(recipient_id=recipient_id, title=title, body=body))

def norm(value):
    return " ".join((value or "").strip().lower().split())

def split_skills(raw):
    seen, result = set(), []
    for item in (raw or "").split(","):
        clean = " ".join(item.strip().split())
        key = norm(clean)
        if clean and key not in seen:
            seen.add(key)
            result.append(clean)
    return result

def skills_for(student, kind):
    return [s.name for s in student.skills if s.kind == kind]

def load_students(db):
    return db.query(Student).order_by(Student.name.asc()).all()

def compatible_pairs(students, current_id=None):
    pairs = []
    for person in students:
        if current_id is not None and person.id == current_id:
            continue
        for offered in skills_for(person, "offer"):
            for wanted in skills_for(person, "want"):
                pairs.append((person, offered, wanted))
    return pairs

def assistant_recommendations(db, current, students, query):
    """Explainable, local matching: no external API or paid model required."""
    synonym_groups = [
        {"python","programming","coding","software","developer"},
        {"robotics","robot","arduino","electronics","automation"},
        {"design","graphic","ui","ux","figma","visual"},
        {"video","editing","filmmaking","film","content","media"},
        {"writing","copywriting","blogging","communication"},
        {"math","mathematics","algebra","statistics","calculus"},
        {"business","entrepreneurship","startup","marketing","finance"},
        {"photography","camera","photo"},
        {"ai","artificial","intelligence","machine","learning","ml","data"},
        {"public","speaking","presentation","debate"},
        {"music","guitar","piano","singing","production"},
        {"language","english","urdu","arabic","translation"}
    ]
    expanded = set(norm(query).split())
    for group in synonym_groups:
        if expanded & group:
            expanded |= group
    results = []
    mine_offers = {norm(x) for x in skills_for(current, "offer")}
    mine_wants = {norm(x) for x in skills_for(current, "want")}
    for person in students:
        if person.id == current.id:
            continue
        offered = skills_for(person, "offer")
        wanted = skills_for(person, "want")
        offer_text = " ".join(offered).lower()
        profile_text = " ".join([person.bio or "", person.university or ""]).lower()
        want_text = " ".join(wanted).lower()
        offer_tokens = set(norm(offer_text).split())
        profile_tokens = set(norm(profile_text).split())
        direct = [skill for skill in offered if norm(skill) in norm(query) or any(t in expanded for t in norm(skill).split())]
        overlap = len(expanded & offer_tokens)
        context_overlap = len(expanded & profile_tokens)
        mutual = [skill for skill in wanted if norm(skill) in mine_offers]
        learns = [skill for skill in offered if norm(skill) in mine_wants]
        score = len(direct)*5 + overlap*2 + context_overlap + len(mutual)*3 + len(learns)*2
        if not query.strip():
            score = len(learns)*4 + len(mutual)*3
        if score > 0:
            reasons = []
            if direct: reasons.append("offers " + ", ".join(direct[:3]))
            if learns: reasons.append("matches what you want to learn")
            if mutual: reasons.append("you can teach " + ", ".join(mutual[:2]))
            if not reasons and context_overlap: reasons.append("shares related interests in their profile")
            results.append((score, person, learns, mutual, reasons))
    results.sort(key=lambda x: x[0], reverse=True)
    return results[:8]

# Visual system — polished black / white / red PeerRelay identity
st.markdown("""
<style<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root{color-scheme:dark;--red:#e31825;--bg:#080808;--surface:#141414;--line:#303030}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.stApp,[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 50% -20%,#241012 0%,#090909 46%,#070707 100%)!important;color:#fff!important}
[data-testid="stHeader"]{background:transparent!important}
.block-container{padding:1rem clamp(18px,3vw,48px) 1rem!important;max-width:1500px!important}
h1,h2,h3,h4,p,label,li,[data-testid="stMarkdownContainer"]{color:#f7f7f7}
h1,h2,h3{font-family:'Manrope',sans-serif;letter-spacing:-.035em}
.hero{padding:30px 34px;border-radius:20px;background:linear-gradient(115deg,#151515,#101010);margin-bottom:22px;border:1px solid #303030;border-left:5px solid var(--red);box-shadow:0 14px 38px #0008}
.hero h1{color:#fff;font-size:36px;margin:0 0 6px}.hero p{color:#c9c9c9;margin:0;font-size:15px}
.eyebrow{letter-spacing:2px;text-transform:uppercase;font-size:11px;font-weight:800;color:#ff626a}
.panel,.metric{background:linear-gradient(145deg,#171717,#101010);border:1px solid #303030;border-radius:18px;padding:22px;box-shadow:0 12px 30px #0005;margin-bottom:16px}
.metric .num{font-size:30px;font-weight:800;color:#ff414b;font-family:Manrope}.metric .lbl{font-size:11px;color:#aaa;font-weight:700;text-transform:uppercase;letter-spacing:1.2px}
.pill{display:inline-block;background:#351114;color:#fff;border:1px solid #76252a;border-radius:99px;padding:6px 11px;font-size:12px;font-weight:700;margin:3px 4px 3px 0}
.small-muted{color:#aaa;font-size:13px}
/* Final visual cleanup: remove stray hero artwork and excess top gutter */
[data-testid="stSidebar"]>div:first-child{padding-top:0!important}
[data-testid="stSidebarHeader"]{height:1.75rem!important;min-height:1.75rem!important;padding:0!important;display:flex!important;background:transparent!important}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.55rem}
.hero{border:0!important;border-left:4px solid #e31825!important;border-radius:18px!important;box-shadow:0 18px 50px #0007!important;background:linear-gradient(112deg,#1b1011 0%,#111 55%,#0b0b0b 100%)!important}
.hero:after{display:none!important;content:none!important}
.hero h1{max-width:100%!important}
.ai-hero{padding:28px 30px;border:1px solid #3a2426;border-left:4px solid #e31825;border-radius:18px;background:radial-gradient(ellipse at 100% 0%,#3b1118 0%,transparent 42%),linear-gradient(120deg,#191919,#0d0d0d);margin:10px 0 22px}
.ai-kicker{font-size:10px;letter-spacing:2.5px;text-transform:uppercase;color:#ff6971;font-weight:800}
.ai-hero h2{font-size:clamp(28px,4vw,42px);margin:8px 0 5px;color:#fff}
.ai-hero p{color:#bbb;margin:0}
.ai-result{padding:18px 20px;border:1px solid #343434;border-radius:15px;background:linear-gradient(145deg,#191919,#101010);margin:10px 0}
.ai-score{display:inline-block;border:1px solid #79232c;background:#351116;color:#ff8b91;padding:5px 10px;border-radius:99px;font-size:11px;font-weight:800}

/* PeerRelay dashboard refinement */
[data-testid="stSidebar"]>div:first-child{padding-top:1.35rem}
.sidebar-brand{display:flex;align-items:center;gap:12px;padding:10px 4px 24px;margin-bottom:20px;border-bottom:1px solid #303030}
.sidebar-brand svg{width:54px;height:48px;flex:0 0 54px;filter:drop-shadow(0 4px 12px #e3182538)}
.sidebar-word{font-family:'Manrope',sans-serif;font-size:25px;line-height:1;font-weight:800;letter-spacing:-1.4px;color:#fff;white-space:nowrap}
.sidebar-word span{color:#ed2632}
.sidebar-tag{font-size:8px;letter-spacing:1.4px;font-weight:800;color:#aaa;margin-top:7px;white-space:nowrap}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:#aaa}
[data-testid="stSidebar"] [role="radiogroup"]{gap:6px}
[data-testid="stSidebar"] [role="radiogroup"] label{padding:8px 10px;border-radius:10px;transition:background .18s ease}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#242424}
[data-testid="stSidebar"] [role="radiogroup"] label[data-checked="true"]{background:linear-gradient(90deg,#391216,#211012);border:1px solid #65232a}
[data-testid="stSidebar"] [role="radiogroup"] label[data-checked="true"] p{color:#fff!important;font-weight:800}
[data-testid="stSidebar"] hr{border-color:#333}
.hero{min-height:230px;display:flex;flex-direction:column;justify-content:center}
.hero:after{content:"";width:190px;height:150px;right:5%;top:50%;transform:translateY(-50%);background:
radial-gradient(circle at 30% 24%,#fff 0 11px,transparent 12px),
radial-gradient(ellipse at 30% 66%,#fff 0 22px,transparent 23px),
radial-gradient(circle at 72% 24%,#e31825 0 11px,transparent 12px),
radial-gradient(ellipse at 72% 66%,#e31825 0 22px,transparent 23px);
opacity:.10}
.hero h1{max-width:70%;font-size:clamp(42px,5vw,68px)!important}
.metric{position:relative;overflow:hidden;min-height:120px;padding:24px!important;background:linear-gradient(145deg,#1b1b1b,#101010)!important}
.metric:after{content:"";position:absolute;right:-22px;bottom:-42px;width:110px;height:110px;border:1px solid #e3182538;border-radius:50%;box-shadow:0 0 0 15px #e3182508,0 0 0 30px #e3182506}
.metric .num{font-size:38px;line-height:1.1;color:#ff4651}
.metric .lbl{margin-top:9px;letter-spacing:1.5px}
.panel{min-height:145px;position:relative;overflow:hidden;background:linear-gradient(145deg,#191919,#101010)!important}
.panel b{font-size:16px;letter-spacing:-.2px}
.pill{padding:7px 13px;background:#321115;border-color:#81232d;color:#fff}
[data-testid="stVerticalBlockBorderWrapper"]{box-shadow:0 10px 26px #0004}
@media(max-width:850px){.hero{min-height:190px}.hero:after{right:0;opacity:.06}.hero h1{max-width:100%}.metric{min-height:100px;padding:17px!important}}

/* Cinematic editorial direction: bold type, dramatic lighting, strong graphic motif */
.hero{position:relative;overflow:hidden;padding:42px 42px!important;background:linear-gradient(110deg,#1b1011 0%,#121212 48%,#080808 100%)!important}
.hero:after{content:"⇄";position:absolute;right:5%;top:50%;transform:translateY(-55%);font-size:clamp(100px,15vw,205px);font-weight:800;color:#e3182520;line-height:1;pointer-events:none}
.hero h1{font-size:clamp(38px,5vw,64px)!important;letter-spacing:-.065em!important;text-transform:uppercase}
.hero .eyebrow{font-size:11px;letter-spacing:3px;color:#ff626b}
h2,h3{font-weight:800!important;text-transform:uppercase;letter-spacing:-.04em!important}
[data-testid="stVerticalBlockBorderWrapper"]{border-color:#363636!important;border-radius:17px!important;background:linear-gradient(145deg,#171717,#101010)!important}
[data-testid="stMetric"]{background:linear-gradient(145deg,#191919,#101010);padding:18px;border-radius:16px;border:1px solid #343434}

.stButton>button{border-radius:11px!important;font-weight:700!important;border:1px solid #414141!important;min-height:48px;color:#fff!important;background:#202020!important;transition:all .18s ease}
.stButton>button:hover{border-color:var(--red)!important;transform:translateY(-1px)}
.stButton>button[kind="primary"]{background:linear-gradient(110deg,#c9101b,#ed2530)!important;border-color:#ed2530!important;color:white!important;box-shadow:0 6px 18px #d7192033}
[data-testid="stSidebar"]{background:#101010!important;border-right:1px solid #292929}
[data-testid="stSidebar"] *{color:#eee!important}
div[data-testid="stForm"],[data-testid="stForm"]{background:linear-gradient(145deg,#151515,#101010)!important;border:1px solid #303030!important;border-radius:20px!important;padding:clamp(24px,3vw,42px)!important;min-height:330px}
.stTextInput input,.stTextArea textarea,.stSelectbox div[data-baseweb="select"],[data-baseweb="input"] input{border-radius:11px!important;background:#222!important;color:#fff!important;border:1px solid #454545!important;min-height:54px}
.stTextInput input:focus,.stTextArea textarea:focus{border-color:#e31825!important;box-shadow:0 0 0 1px #e31825!important}
.stTextInput label,.stTextArea label,.stSelectbox label,[data-testid="stWidgetLabel"] p{color:#eee!important;font-weight:600}
input::placeholder,textarea::placeholder{color:#999!important}
[data-baseweb="tab-list"]{background:#111!important;border-bottom:1px solid #333!important;gap:16px}
[data-baseweb="tab"]{color:#ddd!important;font-weight:700!important;font-size:16px!important}
[data-baseweb="tab"][aria-selected="true"]{border-bottom:3px solid var(--red)!important;color:#fff!important}
.auth-wrap{width:100%;box-sizing:border-box;min-height:0;margin:0 auto 20px;padding:34px clamp(18px,4vw,64px) 30px;background:linear-gradient(135deg,#141414 0%,#0d0d0d 65%,#170b0c 100%);border:1px solid #383838;border-radius:24px;box-shadow:0 22px 70px #000b;text-align:center;position:relative}
.auth-wrap:before{content:"";display:block;position:absolute;left:0;top:0;width:100%;height:3px;background:linear-gradient(90deg,transparent,#e31825 28%,#e31825 72%,transparent);border-radius:24px 24px 0 0}
.brand-lockup{display:flex;align-items:center;justify-content:center;gap:16px;width:100%;margin:0 auto 4px}
.brand-symbol{display:block;flex:0 0 auto;width:clamp(66px,7vw,94px);height:auto;filter:drop-shadow(0 8px 18px #e3182530)}
.brand-word{display:block;white-space:nowrap;font-family:Manrope,sans-serif;font-size:clamp(34px,4.2vw,58px);line-height:1.05;font-weight:800;letter-spacing:-.055em;color:#fff}
.brand-word span{color:#e31825}
.brand-tagline{display:block;text-align:center;letter-spacing:clamp(2px,.45vw,5px);font-size:clamp(9px,1vw,12px);font-weight:800;color:#bdbdbd;margin:8px auto 18px}
.auth-title{font-family:Manrope,sans-serif;font-size:clamp(30px,3.5vw,44px);font-weight:800;line-height:1.1;color:#fff;margin:12px 0 9px;text-align:center}
.auth-sub{color:#c5c5c5;font-size:clamp(13px,1.2vw,16px);line-height:1.5;margin:0 auto 12px;max-width:820px;text-align:center}
.auth-rule{height:4px;width:56px;background:#e31825;border-radius:8px;margin:14px auto 0}
@media(max-width:700px){
 .block-container{padding:.65rem 12px .5rem!important}
 .auth-wrap{padding:24px 14px 20px;border-radius:17px}
 .brand-lockup{gap:10px}.brand-symbol{width:56px}
 .brand-word{font-size:clamp(26px,7vw,38px);letter-spacing:-.06em}
 .brand-tagline{letter-spacing:2px;font-size:9px;margin:8px auto 14px}
 .auth-title{font-size:clamp(27px,7vw,36px);margin:8px 0}.auth-sub{font-size:12px}
 div[data-testid="stForm"]{padding:20px!important;min-height:0}
}
footer{visibility:hidden}

/* PeerRelay cinematic visual system — final overrides */
:root{--relay-red:#e31825;--relay-red-soft:#ff5964;--relay-bg:#080808;--relay-panel:#121212;--relay-line:#2b2b2b}
.block-container{padding-top:1.15rem!important;max-width:1560px!important}
[data-testid="stSidebar"]>div:first-child{padding-top:.25rem!important}
[data-testid="stSidebarHeader"]{height:0!important;min-height:0!important;padding:0!important;margin:0!important;overflow:hidden!important}
.sidebar-brand{padding:12px 4px 20px!important;margin:0 0 16px!important;gap:12px!important}
.sidebar-brand svg{width:58px!important;height:52px!important}
.sidebar-word{font-size:24px!important;letter-spacing:-1px!important}
.hero.hero-grid{position:relative;isolation:isolate;overflow:hidden;display:grid;grid-template-columns:minmax(0,1.35fr) minmax(260px,.65fr);align-items:center;gap:20px;min-height:310px;padding:44px 48px!important;margin:8px 0 30px!important;border:1px solid #343434!important;border-left:5px solid var(--relay-red)!important;border-radius:22px!important;background:radial-gradient(ellipse at 82% 48%,#351014 0%,#171011 24%,transparent 54%),linear-gradient(115deg,#171717 0%,#101010 62%,#0b0b0b 100%)!important;box-shadow:0 22px 70px #0009!important}
.hero.hero-grid:before{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(90deg,transparent 60%,#e3182508);pointer-events:none}
.hero.hero-grid:after{display:none!important;content:none!important}
.hero-copy{position:relative;z-index:2}
.hero-copy .eyebrow{font-size:10px!important;letter-spacing:3px!important;color:#ff6972!important;margin-bottom:15px}
.hero-copy h1{font-family:'Manrope',sans-serif!important;font-size:clamp(48px,6vw,82px)!important;line-height:.98!important;letter-spacing:-.075em!important;margin:0 0 16px!important;max-width:none!important;color:#fff!important}
.hero-copy h1 span{color:var(--relay-red)!important}
.hero-copy p{font-size:clamp(15px,1.5vw,19px)!important;line-height:1.55!important;color:#c5c5c5!important;max-width:620px}
.hero-tags{display:flex;flex-wrap:wrap;gap:9px;margin-top:26px}
.hero-tags span{font-size:9px;letter-spacing:1.5px;font-weight:800;color:#eee;border:1px solid #393939;border-radius:999px;padding:8px 12px;background:#ffffff08}
.hero-art{position:relative;height:225px;min-width:250px;display:flex;align-items:center;justify-content:center}
.orbit{position:absolute;border:1px solid #e3182538;border-radius:50%;transform:rotate(-22deg)}
.orbit-one{width:250px;height:130px}
.orbit-two{width:190px;height:190px;border-color:#ffffff16}
.relay-core{position:absolute;width:68px;height:68px;border-radius:22px;display:grid;place-items:center;background:linear-gradient(145deg,#f02b38,#a90c18);color:white;font-size:21px;font-weight:900;box-shadow:0 0 55px #e3182555;border:1px solid #ff7a82}
.person{position:absolute;width:76px;height:96px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px}
.person b{width:27px;height:27px;border-radius:50%;background:#f5f5f5;display:block}
.person i{width:55px;height:31px;border-radius:30px 30px 12px 12px;background:#eee;display:block}
.person small{font-size:8px;letter-spacing:1.5px;font-weight:900;color:#fff}
.person-a{left:5%;top:22%;transform:rotate(-12deg)}
.person-a b,.person-a i{background:#f2f2f2}
.person-b{right:5%;bottom:12%;transform:rotate(12deg)}
.person-b b,.person-b i{background:#e31825}
.relay-line{position:absolute;inset:0;display:flex;align-items:center;justify-content:space-around;color:#ff6a73;font-size:30px;font-weight:900;opacity:.9}
.ai-hero{position:relative;overflow:hidden;padding:34px 38px!important;border:1px solid #3a292b!important;border-left:5px solid var(--relay-red)!important;border-radius:20px!important;background:radial-gradient(ellipse at 90% 15%,#4a1119 0%,transparent 42%),linear-gradient(115deg,#191919,#0c0c0c)!important;box-shadow:0 18px 48px #0008!important}
.ai-hero:after{content:"✳";position:absolute;right:7%;top:50%;transform:translateY(-50%);font-size:130px;color:#e318251c;pointer-events:none}
.ai-hero h2{font-size:clamp(32px,4vw,48px)!important;letter-spacing:-.055em!important}
.ai-result{border:1px solid #343434!important;border-radius:17px!important;background:linear-gradient(145deg,#181818,#101010)!important;box-shadow:0 12px 34px #0006!important}
[data-testid="stMetric"]{background:linear-gradient(145deg,#191919,#101010);border:1px solid #303030;border-radius:17px;padding:18px 20px;box-shadow:0 10px 30px #0005}
[data-testid="stMetricValue"]{color:#ff505b!important}
[data-testid="stButton"] button[kind="primary"],button[kind="primary"]{background:linear-gradient(100deg,#e31825,#b90f1c)!important;border:1px solid #f14b55!important}
@media(max-width:850px){.hero.hero-grid{grid-template-columns:1fr;min-height:unset;padding:30px 24px!important}.hero-art{height:160px;max-width:340px;width:100%;margin:0 auto}.hero-copy h1{font-size:clamp(42px,12vw,64px)!important}.ai-hero{padding:25px 22px!important}}
</style>
""",unsafe_allow_html=True)

def make_password_hash(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,260000)
    return salt.hex()+":"+digest.hex()

def check_password(password, stored):
    try:
        salt_hex,digest_hex=stored.split(":",1)
        actual=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt_hex),260000)
        return hmac.compare_digest(actual.hex(),digest_hex)
    except Exception:
        return False

with SessionLocal() as db:
    # Add the password column to an existing local demo database if needed.
    try:
        from sqlalchemy import inspect, text as sql_text
        columns=[c["name"] for c in inspect(db.get_bind()).get_columns("students")]
        if "password_hash" not in columns:
            db.execute(sql_text("ALTER TABLE students ADD COLUMN password_hash VARCHAR(255)"))
            db.commit()
    except Exception:
        db.rollback()

    # Do not access st.user until an [auth] configuration exists.
    google_logged_in=False
    google_user=None
    auth_configured=False
    try:
        auth_configured=("auth" in st.secrets)
    except Exception:
        auth_configured=False
    if auth_configured:
        try:
            google_user=st.user
            google_logged_in=bool(google_user.is_logged_in)
        except Exception:
            google_logged_in=False
    if google_logged_in and google_user is not None:
        google_email=(google_user.get("email") or "").strip().lower()
        if google_email:
            person=db.query(Student).filter(Student.email==google_email).first()
            if not person:
                person=Student(name=google_user.get("name") or google_email.split("@")[0],email=google_email)
                db.add(person); db.commit(); st.session_state.profile_setup=True
            st.session_state.student_id=person.id
            st.session_state.authenticated=True

    if not st.session_state.get("authenticated"):
        st.markdown("""
        <section class="auth-wrap">
          <div class="brand-lockup">
            <svg class="brand-symbol" viewBox="0 0 120 92" role="img" aria-label="Students exchanging knowledge">
              <circle cx="27" cy="25" r="13" fill="#fff"/><path d="M7 75c1-22 8-34 20-34s20 12 21 34" fill="#fff"/>
              <circle cx="93" cy="25" r="13" fill="#e31825"/><path d="M72 75c1-22 9-34 21-34s19 12 20 34" fill="#e31825"/>
              <path d="M39 49c10-11 22-14 35-9" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/><path d="m67 31 10 9-12 5" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M81 62c-10 11-22 14-35 9" fill="none" stroke="#e31825" stroke-width="6" stroke-linecap="round"/><path d="m53 80-10-9 12-5" fill="none" stroke="#e31825" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <div class="brand-word">Skill<span>Swap</span></div>
          </div>
          <div class="brand-tagline">TEACH. LEARN. EXCHANGE.</div>
          <div class="auth-title">Skills are better<br>when shared.</div>
          <div class="auth-sub">A student-powered community to teach, learn and grow together. No money. Just skills.</div>
          <div class="auth-rule"></div>
        </section>
        """,unsafe_allow_html=True)
        signin,signup,google=st.tabs(["Sign in","Create account","Google"])
        with signin:
            st.markdown("### Welcome back")
            st.caption("Sign in to continue your learning journey.")
            with st.form("signin_form"):
                email=st.text_input("Student email",placeholder="you@university.edu")
                password=st.text_input("Password",type="password",placeholder="Enter your password")
                submit=st.form_submit_button("Sign in",type="primary",use_container_width=True)
                if submit:
                    person=db.query(Student).filter(Student.email==email.strip().lower()).first()
                    if person and person.password_hash and check_password(password,person.password_hash):
                        st.session_state.student_id=person.id; st.session_state.authenticated=True
                        st.session_state.profile_setup=False; st.rerun()
                    else: st.error("Email or password is incorrect.")
        with signup:
            st.markdown("### Create your account")
            st.caption("Join the community and start exchanging skills.")
            with st.form("signup_form"):
                name=st.text_input("Full name",placeholder="Your name")
                email=st.text_input("Student email",placeholder="you@university.edu")
                password=st.text_input("Create password",type="password",placeholder="At least 8 characters")
                confirm=st.text_input("Confirm password",type="password")
                submit=st.form_submit_button("Create account",type="primary",use_container_width=True)
                if submit:
                    normalized=email.strip().lower()
                    if not name.strip() or "@" not in normalized: st.error("Enter your name and a valid email.")
                    elif len(password)<8: st.error("Use a password with at least 8 characters.")
                    elif password!=confirm: st.error("The passwords do not match.")
                    elif db.query(Student).filter(Student.email==normalized).first(): st.error("An account with this email already exists. Sign in instead.")
                    else:
                        person=Student(name=name.strip(),email=normalized,password_hash=make_password_hash(password))
                        db.add(person); db.commit()
                        st.session_state.student_id=person.id; st.session_state.authenticated=True
                        st.session_state.profile_setup=True; st.rerun()
        with google:
            st.markdown("### Continue with Google")
            st.caption("Securely sign in with your Google account.")
            if st.button("Continue with Google",type="primary",use_container_width=True):
                try: st.login()
                except Exception: st.warning("Google sign-in will activate after the OAuth settings are added to Streamlit Secrets.")
        st.stop()

    current=db.get(Student,st.session_state.get("student_id"))
    if not current:
        st.session_state.authenticated=False; st.rerun()

    if st.session_state.get("profile_setup"):
        st.markdown('<div class="hero"><div class="eyebrow">YOUR PROFILE · GET STARTED</div><h1>Build your student profile</h1><p>Tell the community what you can teach and what you want to learn.</p></div>',unsafe_allow_html=True)
        with st.form("first_profile_setup"):
            university=st.text_input("University / institution")
            bio=st.text_area("A little about you",placeholder="Your interests, experience and what you enjoy sharing…")
            avatar=st.file_uploader("Profile picture (optional)",type=["png","jpg","jpeg","webp"],help="Upload a square photo if possible. Maximum 2 MB.")
            offered=st.text_input("Skills you can teach",placeholder="Python, graphic design, video editing")
            wanted=st.text_input("Skills you want to learn",placeholder="UI/UX, public speaking, robotics")
            save=st.form_submit_button("Save profile and enter PeerRelay",type="primary",use_container_width=True)
            if save:
                if not split_skills(offered) or not split_skills(wanted):
                    st.error("Add at least one skill you can teach and one skill you want to learn.")
                else:
                    current.university=university.strip(); current.bio=bio.strip()
                    if avatar is not None:
                        if len(avatar.getvalue()) > 2*1024*1024:
                            st.error("Profile picture must be 2 MB or smaller."); st.stop()
                        current.avatar_data=base64.b64encode(avatar.getvalue()).decode("ascii")
                    current.skills.clear()
                    current.skills.extend([Skill(name=x,kind="offer") for x in split_skills(offered)])
                    current.skills.extend([Skill(name=x,kind="want") for x in split_skills(wanted)])
                    db.commit(); st.session_state.profile_setup=False; st.rerun()
        st.stop()

    st.markdown("""
    <section class="hero hero-grid">
      <div class="hero-copy">
        <div class="eyebrow">A CAMPUS COMMUNITY · BUILT TO CONNECT</div>
        <h1>PEER<span>RELAY</span></h1>
        <p>Pass knowledge forward. Find your people. Build something together.</p>
        <div class="hero-tags"><span>01 / TEACH</span><span>02 / CONNECT</span><span>03 / GROW</span></div>
      </div>
      <div class="hero-art" aria-hidden="true">
        <div class="orbit orbit-one"></div><div class="orbit orbit-two"></div>
        <div class="person person-a"><b></b><i></i><small>SHARE</small></div>
        <div class="person person-b"><b></b><i></i><small>LEARN</small></div>
        <div class="relay-line"><span>↗</span><span>↙</span></div>
        <div class="relay-core">PR</div>
      </div>
    </section>
    """,unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("""
        <div class="sidebar-brand">
          <svg viewBox="0 0 120 92" role="img" aria-label="PeerRelay logo">
            <circle cx="27" cy="25" r="13" fill="#fff"/>
            <path d="M7 75c1-22 8-34 20-34s20 12 21 34" fill="#fff"/>
            <circle cx="93" cy="25" r="13" fill="#e31825"/>
            <path d="M72 75c1-22 9-34 21-34s19 12 20 34" fill="#e31825"/>
            <path d="M39 49c10-11 22-14 35-9" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/>
            <path d="m67 31 10 9-12 5" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M81 62c-10 11-22 14-35 9" fill="none" stroke="#e31825" stroke-width="6" stroke-linecap="round"/>
            <path d="m53 80-10-9 12-5" fill="none" stroke="#e31825" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          <div><div class="sidebar-word">Skill<span>Swap</span></div><div class="sidebar-tag">TEACH · LEARN · EXCHANGE</div></div>
        </div>
        """,unsafe_allow_html=True)
        unread_count=db.query(Notification).filter(Notification.recipient_id==current.id,Notification.is_read==False).count()
        st.caption(f"🔔 {unread_count} unread notification(s)")
        st.caption(f"Signed in as {current.name}")
        page=st.radio("NAVIGATION",["Overview","Discover skills","Smart matches","AI Match Assistant","Exchange requests","Messages","Schedule sessions","Saved students","Reviews","Notifications","My profile"],label_visibility="visible")
        st.markdown("---")
        if st.button("Sign out",use_container_width=True):
            st.session_state.authenticated=False; st.session_state.student_id=None
            try:
                if st.user.is_logged_in:
                    st.logout()
            except (KeyError, AttributeError, RuntimeError):
                pass
            st.rerun()
        st.caption("AIRICE '26 · Vibe Coding Challenge")
    students=load_students(db)
    if page == "Overview":
        if True:
            all_exchanges = db.query(Exchange).filter((Exchange.sender_id == current.id) | (Exchange.receiver_id == current.id)).all()
            pending = sum(x.status == "Pending" and x.receiver_id == current.id for x in all_exchanges)
            accepted = sum(x.status == "Accepted" for x in all_exchanges)
            completed = sum(x.status == "Completed" for x in all_exchanges)
            st.markdown(f"### Welcome back, {current.name.split()[0]} 👋")
            st.caption("Your learning network at a glance.")
            c1,c2,c3,c4 = st.columns(4)
            for col,number,label in [(c1,len(current.skills), "Your skills"),(c2,pending,"Incoming requests"),(c3,accepted,"Active exchanges"),(c4,completed,"Completed")]:
                col.markdown(f'<div class="metric"><div class="num">{number}</div><div class="lbl">{label}</div></div>',unsafe_allow_html=True)
            st.markdown("### Your skill snapshot")
            a,b=st.columns(2)
            with a:
                st.markdown('<div class="panel"><b>🎓 Skills you offer</b><br><br>'+("".join(f'<span class="pill">{s}</span>' for s in skills_for(current,"offer")) or '<span class="small-muted">Add skills in My profile.</span>')+'</div>',unsafe_allow_html=True)
            with b:
                st.markdown('<div class="panel"><b>🌱 Skills you want to learn</b><br><br>'+("".join(f'<span class="pill">{s}</span>' for s in skills_for(current,"want")) or '<span class="small-muted">Add learning goals in My profile.</span>')+'</div>',unsafe_allow_html=True)
            st.markdown("### Quick actions")
            q1,q2,q3=st.columns(3)
            with q1:
                if st.button("🔎 Explore marketplace",use_container_width=True): st.session_state.nav_target="Discover skills"; st.rerun()
            with q2:
                if st.button("✨ Find my matches",use_container_width=True): st.session_state.nav_target="Smart matches"; st.rerun()
            with q3:
                if st.button("📨 View requests",use_container_width=True): st.session_state.nav_target="Exchange requests"; st.rerun()

    elif page == "Discover skills":
        st.subheader("Discover the marketplace")
        st.write("Find students who can teach something you want to learn.")
        query = st.text_input("Search skills or students",placeholder="Try Python, design, marketing…")
        category = st.selectbox("Filter by category",["All categories","Technology","Design","Business & Marketing","Media","Communication","Other"])
        category_map={"Technology":["python","programming","coding","web","robotics","data","ai"],"Design":["design","illustration","photoshop","figma","canva"],"Business & Marketing":["marketing","business","seo","sales","finance"],"Media":["video","editing","photography","animation"],"Communication":["public speaking","writing","language","communication"]}
        found=[]
        for person in students:
            if current and person.id == current.id: continue
            for skill in skills_for(person,"offer"):
                haystack=(skill+" "+person.name+" "+person.university).lower()
                if query and query.lower() not in haystack: continue
                if category!="All categories":
                    keys=category_map.get(category,[])
                    if not any(k in skill.lower() for k in keys): continue
                found.append((person,skill))
        if not found: st.info("No matching skills yet. Try another search, or be the first to add that skill.")
        else:
            st.caption(f"{len(found)} skill listing(s) found")
            for person,skill in found:
                with st.container(border=True):
                    left,right=st.columns([4,1])
                    with left:
                        st.markdown(f"**{skill}**")
                        st.write(f"👤 {person.name} · {person.university or 'University student'}")
                        st.caption(person.bio or "Open to sharing knowledge with fellow students.")
                    with right:
                        already_saved=db.query(SavedStudent).filter(SavedStudent.student_id==current.id,SavedStudent.saved_student_id==person.id).first()
                        if already_saved:
                            st.caption("🔖 Saved")
                        elif st.button("＋ Save student",key=f"save_{person.id}_{skill}",use_container_width=True):
                            db.add(SavedStudent(student_id=current.id,saved_student_id=person.id)); db.commit(); st.rerun()
                        if current and st.button("Request exchange",key=f"req_{person.id}_{skill}",type="primary",use_container_width=True):
                            my_wants={norm(x):x for x in skills_for(current,"want")}
                            their_wants={norm(x):x for x in skills_for(person,"want")}
                            my_offer=next((x for x in skills_for(current,"offer") if norm(x) in their_wants),None)
                            if norm(skill) not in my_wants or not my_offer:
                                st.warning("To request a fair swap, add this skill to your learning goals and offer a skill this student wants.")
                            elif db.query(Exchange).filter(Exchange.sender_id==current.id,Exchange.receiver_id==person.id,Exchange.status.in_(["Pending","Accepted"])).first():
                                st.info("You already have an active request with this student.")
                            else:
                                db.add(Exchange(sender_id=current.id,receiver_id=person.id,skill_from_receiver=skill,skill_from_sender=my_offer,message=f"I'd love to learn {skill} and can teach {my_offer}."))
                                notify(db,person.id,"New skill exchange request",f"{current.name} wants to exchange {my_offer} for {skill}.")
                                db.commit(); st.success("Exchange request sent!"); st.rerun()
                        elif not current:
                            st.caption("Create a profile to request")

    elif page == "Smart matches":
        st.subheader("✨ Your smart skill matches")
        st.write("We compare what you want to learn with what others offer, then check whether you can teach something they want in return.")
        if not current:
            st.info("Create a student profile first.")
        else:
            matches=[]
            mine_wants={norm(x):x for x in skills_for(current,"want")}
            mine_offers={norm(x):x for x in skills_for(current,"offer")}
            for person in students:
                if person.id==current.id: continue
                their_offers={norm(x):x for x in skills_for(person,"offer")}
                their_wants={norm(x):x for x in skills_for(person,"want")}
                learn=[(their_offers[k],mine_wants[k]) for k in mine_wants.keys() & their_offers.keys()]
                teach=[(mine_offers[k],their_wants[k]) for k in mine_offers.keys() & their_wants.keys()]
                if learn:
                    score=(len(learn)+len(teach)*2)
                    matches.append((score,person,learn,teach))
            matches.sort(key=lambda x:x[0],reverse=True)
            if not matches: st.info("No complementary matches yet. Add skills you offer and want in My profile, then invite classmates to join.")
            for score,person,learn,teach in matches:
                with st.container(border=True):
                    st.markdown(f"### {person.name}  <span class='pill'>Match score {score}</span>",unsafe_allow_html=True)
                    st.caption(person.university or "University student")
                    for offered,wanted in learn: st.markdown(f"🟢 **You can learn:** {offered} from {person.name}")
                    for offered,wanted in teach: st.markdown(f"🔵 **You can teach:** {offered} to {person.name}")
                    if learn and teach:
                        st.success("Two-way exchange found — both students have something the other wants.")
                    elif learn:
                        st.info("Learning match found. Add a skill this student wants to strengthen the swap.")
                    if st.button("Send exchange request",key=f"match_{person.id}",type="primary"):
                        if not learn or not teach:
                            st.warning("A two-way peer exchange is needed. Update your profile or theirs before requesting.")
                        elif db.query(Exchange).filter(Exchange.sender_id==current.id,Exchange.receiver_id==person.id,Exchange.status.in_(["Pending","Accepted"])).first():
                            st.info("You already have an active request with this student.")
                        else:
                            db.add(Exchange(sender_id=current.id,receiver_id=person.id,skill_from_receiver=learn[0][0],skill_from_sender=teach[0][0],message=f"Let's exchange {learn[0][0]} for {teach[0][0]}."))
                            notify(db,person.id,"New skill exchange request",f"{current.name} proposed a two-way exchange.")
                            db.commit(); st.success("Request sent!"); st.rerun()

    elif page == "AI Match Assistant":
        st.markdown("""
        <div class="ai-hero">
          <div class="ai-kicker">PEERRELAY INTELLIGENCE · PERSONAL MATCHMAKER</div>
          <h2>Find your people.</h2>
          <p>Tell the assistant what excites you, what you want to build, or what you want to learn. It ranks students with related skills and interests.</p>
        </div>
        """,unsafe_allow_html=True)
        st.markdown("### What are you interested in?")
        st.caption("Try describing a project, a subject, a hobby, or a skill you want to pick up.")
        with st.form("ai_match_assistant_form"):
            interest_query=st.text_area("Describe your interests",placeholder="Example: I love robotics, Arduino and building practical projects. I'd also like to learn graphic design.",height=110)
            submitted=st.form_submit_button("✦ Find my people",type="primary",use_container_width=True)
        if submitted:
            st.session_state.ai_match_query=interest_query.strip()
        query=st.session_state.get("ai_match_query","")
        if query:
            st.markdown("### Your recommended connections")
            recommendations=assistant_recommendations(db,current,students,query)
            if not recommendations:
                st.info("I couldn't find a close match yet. Try broader interests, or add more skills and a short bio to your profile.")
            else:
                st.caption(f"Found {len(recommendations)} students with related skills or interests. Matches are ranked using profile skills, interests and possible two-way swaps.")
                for score,person,learns,teaches,reasons in recommendations:
                    with st.container(border=True):
                        top_left,top_right=st.columns([4,1])
                        with top_left:
                            st.markdown(f"### {person.name}")
                            st.caption(person.university or "Student community member")
                        with top_right:
                            st.markdown(f'<span class="ai-score">RELEVANCE {min(98,55+score*5)}%</span>',unsafe_allow_html=True)
                        if person.bio:
                            st.write(person.bio[:260])
                        if skills_for(person,"offer"):
                            st.markdown("**Can teach:** " + " · ".join(skills_for(person,"offer")[:6]))
                        if skills_for(person,"want"):
                            st.markdown("**Wants to learn:** " + " · ".join(skills_for(person,"want")[:6]))
                        if reasons:
                            st.caption("Why this match: " + "; ".join(reasons))
                        actions=st.columns(2)
                        with actions[0]:
                            if db.query(SavedStudent).filter(SavedStudent.student_id==current.id,SavedStudent.saved_student_id==person.id).first():
                                st.button("✓ Saved",key=f"ai_saved_{person.id}",disabled=True,use_container_width=True)
                            elif st.button("＋ Save connection",key=f"ai_save_{person.id}",use_container_width=True):
                                db.add(SavedStudent(student_id=current.id,saved_student_id=person.id)); db.commit(); st.rerun()
                        with actions[1]:
                            active_request=db.query(Exchange).filter(Exchange.sender_id==current.id,Exchange.receiver_id==person.id,Exchange.status.in_(["Pending","Accepted"])).first()
                            if learns and teaches and not active_request:
                                if st.button("Request peer exchange",key=f"ai_request_{person.id}",type="primary",use_container_width=True):
                                    db.add(Exchange(sender_id=current.id,receiver_id=person.id,skill_from_receiver=learns[0],skill_from_sender=teaches[0],message=f"I found you through PeerRelay's Match Assistant. I'd love to exchange {learns[0]} for {teaches[0]}."))
                                    notify(db,person.id,"New AI-assisted skill match",f"{current.name} found a possible skill exchange with you.")
                                    db.commit(); st.success("Request sent!"); st.rerun()
                            elif active_request:
                                st.button("Request already active",key=f"ai_active_{person.id}",disabled=True,use_container_width=True)
                            else:
                                st.button("Add a matching skill to swap",key=f"ai_no_swap_{person.id}",disabled=True,use_container_width=True)
        else:
            st.info("Your assistant is ready. Describe your interests above to get personalised student recommendations.")
            st.markdown("**Ideas to try**")
            st.write("• Robotics, electronics and building things")
            st.write("• UI/UX design, illustration and creative tools")
            st.write("• Entrepreneurship, marketing and startups")
            st.write("• Coding, AI and data science")

    elif page == "Exchange requests":
        st.subheader("📨 Exchange dashboard")
        if not current:
            st.info("Create a profile first.")
        else:
            incoming=db.query(Exchange).filter(Exchange.receiver_id==current.id).order_by(Exchange.created_at.desc()).all()
            outgoing=db.query(Exchange).filter(Exchange.sender_id==current.id).order_by(Exchange.created_at.desc()).all()
            tab1,tab2=st.tabs(["Incoming","Sent by me"])
            with tab1:
                if not incoming: st.info("No incoming requests yet.")
                for ex in incoming:
                    sender=db.get(Student,ex.sender_id)
                    with st.container(border=True):
                        st.markdown(f"**{sender.name if sender else 'Student'}** wants to exchange skills")
                        st.write(f"They offer: **{ex.skill_from_sender}**  ↔  You offer: **{ex.skill_from_receiver}**")
                        st.caption(f"Status: {ex.status} · {ex.created_at.strftime('%d %b %Y')}")
                        if ex.status=="Pending":
                            x,y=st.columns(2)
                            with x:
                                if st.button("Accept",key=f"accept_{ex.id}",type="primary",use_container_width=True):
                                    ex.status="Accepted"; notify(db,ex.sender_id,"Exchange accepted",f"{current.name} accepted your skill exchange."); db.commit(); st.rerun()
                            with y:
                                if st.button("Decline",key=f"decline_{ex.id}",use_container_width=True):
                                    ex.status="Rejected"; notify(db,ex.sender_id,"Exchange declined",f"{current.name} declined your request."); db.commit(); st.rerun()
                        elif ex.status=="Accepted":
                            if st.button("Mark completed",key=f"done_in_{ex.id}"): ex.status="Completed"; db.commit(); st.rerun()
            with tab2:
                if not outgoing: st.info("You haven't sent any requests yet.")
                for ex in outgoing:
                    receiver=db.get(Student,ex.receiver_id)
                    with st.container(border=True):
                        st.markdown(f"**{receiver.name if receiver else 'Student'}**")
                        st.write(f"You offer: **{ex.skill_from_sender}**  ↔  They offer: **{ex.skill_from_receiver}**")
                        st.caption(f"Status: {ex.status} · {ex.created_at.strftime('%d %b %Y')}")
                        if ex.status=="Accepted":
                            if st.button("Mark completed",key=f"done_out_{ex.id}"): ex.status="Completed"; db.commit(); st.rerun()

    elif page == "Messages":
        st.markdown("## 💬 DIRECT MESSAGES")
        st.caption("Coordinate your skill exchange with the other student.")
        conversations=db.query(Exchange).filter(Exchange.status.in_(["Pending","Accepted","Completed"]),((Exchange.sender_id==current.id)|(Exchange.receiver_id==current.id))).order_by(Exchange.created_at.desc()).all()
        if not conversations: st.info("Your conversations appear after you send or receive an exchange request.")
        else:
            labels={ex.id:f"{db.get(Student,ex.receiver_id if ex.sender_id==current.id else ex.sender_id).name} · {ex.skill_from_sender} ↔ {ex.skill_from_receiver}" for ex in conversations}
            chosen=st.selectbox("Choose conversation",list(labels),format_func=lambda x:labels[x])
            ex=next(x for x in conversations if x.id==chosen)
            other_id=ex.receiver_id if ex.sender_id==current.id else ex.sender_id
            messages=db.query(Message).filter(Message.exchange_id==ex.id).order_by(Message.created_at.asc()).all()
            for msg in messages:
                sender=db.get(Student,msg.sender_id)
                st.markdown(f"**{sender.name if sender else 'Student'}** · {msg.created_at.strftime('%d %b, %H:%M')}")
                st.write(msg.body)
            with st.form(f"message_form_{ex.id}"):
                body=st.text_area("Your message",placeholder="Suggest a time, ask a question, or share learning goals…",max_chars=1500)
                if st.form_submit_button("Send message",type="primary",use_container_width=True):
                    if body.strip():
                        db.add(Message(exchange_id=ex.id,sender_id=current.id,receiver_id=other_id,body=body.strip()))
                        notify(db,other_id,"New message",f"{current.name} sent you a message about your skill exchange.")
                        db.commit(); st.rerun()
                    else: st.warning("Write a message first.")

    elif page == "Schedule sessions":
        st.markdown("## 🗓️ PLAN A SKILL SESSION")
        st.caption("Turn an accepted exchange into a real learning session.")
        active=db.query(Exchange).filter(Exchange.status=="Accepted",((Exchange.sender_id==current.id)|(Exchange.receiver_id==current.id))).all()
        if not active: st.info("You need an accepted exchange before scheduling a session.")
        else:
            opts={ex.id:f"{db.get(Student,ex.receiver_id if ex.sender_id==current.id else ex.sender_id).name} · {ex.skill_from_sender} ↔ {ex.skill_from_receiver}" for ex in active}
            with st.form("schedule_session"):
                exchange_id=st.selectbox("Exchange",list(opts),format_func=lambda x:opts[x])
                day=st.date_input("Date")
                at=st.time_input("Time")
                mode=st.selectbox("Session format",["Online","In person"])
                location=st.text_input("Meeting link or location",placeholder="Video call link or campus location")
                notes=st.text_area("Session agenda",placeholder="What will you cover?")
                if st.form_submit_button("Propose session",type="primary",use_container_width=True):
                    ex=next(x for x in active if x.id==exchange_id)
                    other_id=ex.receiver_id if ex.sender_id==current.id else ex.sender_id
                    db.add(SessionPlan(exchange_id=exchange_id,proposer_id=current.id,scheduled_for=datetime.combine(day,at),mode=mode,location=location.strip(),notes=notes.strip()))
                    notify(db,other_id,"New session proposed",f"{current.name} proposed a session for {day.strftime('%d %b %Y')} at {at.strftime('%H:%M')}.")
                    db.commit(); st.success("Session proposal sent.")
        plans=db.query(SessionPlan).join(Exchange,SessionPlan.exchange_id==Exchange.id).filter((Exchange.sender_id==current.id)|(Exchange.receiver_id==current.id)).order_by(SessionPlan.scheduled_for.asc()).all()
        st.markdown("### YOUR SESSION TIMELINE")
        if not plans: st.caption("Your scheduled sessions will appear here.")
        for plan in plans:
            ex=db.get(Exchange,plan.exchange_id); other=db.get(Student,ex.receiver_id if ex.sender_id==current.id else ex.sender_id)
            with st.container(border=True):
                st.markdown(f"**{plan.scheduled_for.strftime('%a, %d %b %Y · %H:%M')}** — {other.name}")
                st.write(f"{plan.mode} · {plan.location or 'Location to be confirmed'}")
                if plan.notes: st.caption(plan.notes)
                st.caption(f"Status: {plan.status}")
                if plan.proposer_id!=current.id and plan.status=="Proposed":
                    a,b=st.columns(2)
                    with a:
                        if st.button("Confirm session",key=f"confirm_plan_{plan.id}",type="primary"):
                            plan.status="Confirmed"; notify(db,plan.proposer_id,"Session confirmed",f"{current.name} confirmed your proposed session."); db.commit(); st.rerun()
                    with b:
                        if st.button("Decline session",key=f"decline_plan_{plan.id}"):
                            plan.status="Declined"; notify(db,plan.proposer_id,"Session declined",f"{current.name} declined your proposed session."); db.commit(); st.rerun()

    elif page == "Saved students":
        st.markdown("## 🔖 YOUR SAVED STUDENTS")
        saved=db.query(SavedStudent).filter(SavedStudent.student_id==current.id).all()
        if not saved: st.info("Save students from Discover skills to build your shortlist.")
        for item in saved:
            person=db.get(Student,item.saved_student_id)
            if person:
                with st.container(border=True):
                    st.markdown(f"### {person.name}")
                    st.caption(person.university or "Student")
                    st.write(person.bio or "Ready to exchange skills.")
                    if st.button("Remove from saved",key=f"unsave_{item.id}"):
                        db.delete(item); db.commit(); st.rerun()

    elif page == "Reviews":
        st.markdown("## ⭐ COMMUNITY REVIEWS")
        st.caption("Leave feedback after completing a skill exchange.")
        completed_exchanges=db.query(Exchange).filter(Exchange.status=="Completed",((Exchange.sender_id==current.id)|(Exchange.receiver_id==current.id))).all()
        if not completed_exchanges: st.info("Completed exchanges will appear here when you are ready to leave feedback.")
        for ex in completed_exchanges:
            other_id=ex.receiver_id if ex.sender_id==current.id else ex.sender_id
            other=db.get(Student,other_id)
            existing=db.query(Review).filter(Review.exchange_id==ex.id,Review.reviewer_id==current.id).first()
            with st.container(border=True):
                st.markdown(f"### {other.name if other else 'Student'}")
                if existing:
                    st.write(f"Your rating: {'⭐'*existing.rating}")
                    st.caption(existing.comment)
                else:
                    with st.form(f"review_{ex.id}"):
                        rating=st.slider("Rate this exchange",1,5,5)
                        comment=st.text_area("Your feedback",placeholder="What went well?")
                        if st.form_submit_button("Publish review",type="primary"):
                            db.add(Review(exchange_id=ex.id,reviewer_id=current.id,reviewee_id=other_id,rating=rating,comment=comment.strip()))
                            notify(db,other_id,"You received a review",f"{current.name} left feedback after your skill exchange.")
                            db.commit(); st.success("Review published."); st.rerun()
        st.markdown("### STUDENT FEEDBACK")
        reviews=db.query(Review).filter(Review.reviewee_id==current.id).order_by(Review.created_at.desc()).all()
        if not reviews: st.caption("You have not received reviews yet.")
        for review in reviews:
            reviewer=db.get(Student,review.reviewer_id)
            st.markdown(f"**{reviewer.name if reviewer else 'Student'}** · {'⭐'*review.rating}")
            if review.comment: st.write(review.comment)

    elif page == "Notifications":
        st.markdown("## 🔔 NOTIFICATION CENTRE")
        notes=db.query(Notification).filter(Notification.recipient_id==current.id).order_by(Notification.created_at.desc()).limit(100).all()
        unread=[n for n in notes if not n.is_read]
        c1,c2=st.columns([3,1])
        with c1: st.caption(f"{len(unread)} unread · {len(notes)} recent notifications")
        with c2:
            if unread and st.button("Mark all as read",use_container_width=True):
                for n in unread: n.is_read=True
                db.commit(); st.rerun()
        if not notes: st.info("You are all caught up. New exchange activity will appear here.")
        for note in notes:
            with st.container(border=True):
                st.markdown(f"### {'🔴' if not note.is_read else '⚪'} {note.title}")
                st.write(note.body)
                st.caption(note.created_at.strftime("%d %b %Y · %H:%M"))
                if not note.is_read and st.button("Mark as read",key=f"read_{note.id}"):
                    note.is_read=True; db.commit(); st.rerun()

    elif page == "My profile":
        st.subheader("👤 My student profile")
        if not current:
            st.info("Create your first profile from the Overview page.")
        else:
            if current.avatar_data:
                try: st.image(base64.b64decode(current.avatar_data),width=112,caption="Your profile picture")
                except Exception: st.caption("Profile picture preview unavailable.")
            with st.form("edit_profile"):
                name=st.text_input("Full name",value=current.name)
                university=st.text_input("University",value=current.university or "")
                bio=st.text_area("About you",value=current.bio or "",placeholder="What do you enjoy teaching? What are you hoping to learn?")
                avatar=st.file_uploader("Change profile picture (optional)",type=["png","jpg","jpeg","webp"],help="Maximum 2 MB.")
                remove_avatar=st.checkbox("Remove current profile picture",value=False) if current.avatar_data else False
                offered=st.text_input("Skills you offer (comma-separated)",value=", ".join(skills_for(current,"offer")))
                wanted=st.text_input("Skills you want to learn (comma-separated)",value=", ".join(skills_for(current,"want")))
                save=st.form_submit_button("Save profile",type="primary",use_container_width=True)
                if save:
                    if not name.strip(): st.error("Name cannot be empty.")
                    elif avatar is not None and len(avatar.getvalue()) > 2*1024*1024: st.error("Profile picture must be 2 MB or smaller.")
                    else:
                        current.name=name.strip(); current.university=university.strip(); current.bio=bio.strip()
                        if remove_avatar: current.avatar_data=None
                        elif avatar is not None: current.avatar_data=base64.b64encode(avatar.getvalue()).decode("ascii")
                        current.skills.clear()
                        current.skills.extend([Skill(name=x,kind="offer") for x in split_skills(offered)])
                        current.skills.extend([Skill(name=x,kind="want") for x in split_skills(wanted)])
                        db.commit(); st.success("Profile updated!"); st.rerun()
            st.caption(f"Account email: {current.email}")

    st.markdown("---")
    st.caption("PeerRelay · Learn together, grow together · AIRICE '26")

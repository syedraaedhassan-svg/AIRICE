import os
from datetime import datetime
import streamlit as st
from sqlalchemy import create_engine, String, Integer, DateTime, ForeignKey, Text, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

st.set_page_config(page_title="SkillSwap | Student Skill Exchange", page_icon="🔁", layout="wide", initial_sidebar_state="expanded")

class Base(DeclarativeBase):
    pass

class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    university: Mapped[str] = mapped_column(String(180), default="")
    bio: Mapped[str] = mapped_column(Text, default="")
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
def setup_database():
    engine = get_database()
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)

SessionLocal = setup_database()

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

# Visual system
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root{--ink:#18233b;--muted:#718096;--line:#e8edf4;--blue:#536dfe;--mint:#dff8ef}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.stApp{background:linear-gradient(145deg,#f7f9ff 0%,#f5fbfa 52%,#f8f9ff 100%);color:var(--ink)}
.block-container{padding-top:2rem;max-width:1240px}
h1,h2,h3{font-family:'Manrope',sans-serif;color:#18233b}
.hero{padding:28px 30px;border-radius:22px;background:linear-gradient(115deg,#172554,#3449a8 68%,#6278ff);color:white;margin-bottom:22px;box-shadow:0 14px 35px #253b801b}
.hero h1{color:white;font-size:36px;margin:0 0 6px}.hero p{color:#dce5ff;margin:0;font-size:15px}
.eyebrow{letter-spacing:2px;text-transform:uppercase;font-size:11px;font-weight:800;color:#a8b9ff}
.panel{background:white;border:1px solid #e8edf4;border-radius:18px;padding:20px 22px;box-shadow:0 8px 24px #1e31500a;margin-bottom:14px}
.metric{background:white;border:1px solid #e8edf4;border-radius:16px;padding:17px 18px}
.metric .num{font-size:29px;font-weight:800;color:#273a80;font-family:Manrope}.metric .lbl{font-size:12px;color:#718096;font-weight:700;text-transform:uppercase;letter-spacing:1px}
.pill{display:inline-block;background:#edf1ff;color:#4358c9;border-radius:99px;padding:5px 10px;font-size:12px;font-weight:700;margin:3px 4px 3px 0}
.small-muted{color:#718096;font-size:13px}
.stButton>button{border-radius:11px;font-weight:700;border:1px solid #dfe5f0;min-height:40px}
.stButton>button[kind="primary"]{background:#536dfe;border-color:#536dfe}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid #e8edf4}
[data-testid="stSidebar"] .stRadio label{font-weight:600}
div[data-testid="stForm"]{background:white;border:1px solid #e8edf4;border-radius:16px;padding:18px}
.stTextInput input,.stTextArea textarea,.stSelectbox div[data-baseweb="select"]{border-radius:10px}
footer{visibility:hidden}
</style>
""", unsafe_allow_html=True)

with SessionLocal() as db:
    students = load_students(db)
    st.markdown('<div class="hero"><div class="eyebrow">A campus community, powered by collaboration</div><h1>SkillSwap <span style="font-size:24px">↗</span></h1><p>Trade what you know. Learn what you love. No money. Just skills.</p></div>', unsafe_allow_html=True)

    # Identity is a lightweight competition demo profile selector, not production authentication.
    with st.sidebar:
        st.markdown("## 🔁 SkillSwap")
        st.caption("Student skill exchange")
        st.markdown("---")
        st.markdown("**Your demo profile**")
        if students:
            labels = {f"{s.name} · {s.university or 'Student'}": s.id for s in students}
            current_label = next((label for label, sid in labels.items() if sid == st.session_state.get("student_id")), list(labels)[0])
            chosen = st.selectbox("Continue as", list(labels), index=list(labels).index(current_label))
            st.session_state.student_id = labels[chosen]
        else:
            st.info("Create your student profile to get started.")
        page = st.radio("NAVIGATION", ["Overview", "Discover skills", "Smart matches", "Exchange requests", "My profile"], label_visibility="visible")
        st.markdown("---")
        st.caption("AIRICE '26 · Vibe Coding Challenge")

    current = db.get(Student, st.session_state.get("student_id")) if students else None
    if page == "Overview":
        if not current:
            st.subheader("Welcome to your skill exchange community")
            st.write("Create a profile to start discovering people, sharing skills and finding learning partners.")
            with st.form("quick_profile"):
                name = st.text_input("Full name")
                email = st.text_input("Student email")
                university = st.text_input("University")
                offered = st.text_input("Skills you can teach", placeholder="Graphic design, Python, video editing")
                wanted = st.text_input("Skills you want to learn", placeholder="UI/UX, public speaking")
                submitted = st.form_submit_button("Create my profile", type="primary", use_container_width=True)
                if submitted:
                    if not name.strip() or not email.strip() or "@" not in email:
                        st.error("Enter your name and a valid email address.")
                    elif db.query(Student).filter(Student.email == email.strip().lower()).first():
                        st.error("That email already has a profile. Select it from the sidebar.")
                    else:
                        person = Student(name=name.strip(), email=email.strip().lower(), university=university.strip())
                        person.skills = [Skill(name=x, kind="offer") for x in split_skills(offered)] + [Skill(name=x, kind="want") for x in split_skills(wanted)]
                        db.add(person); db.commit(); st.session_state.student_id = person.id
                        st.success("Profile created!"); st.rerun()
        else:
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
                        if current and st.button("Request exchange",key=f"req_{person.id}_{skill}",type="primary",use_container_width=True):
                            my_wants={norm(x):x for x in skills_for(current,"want")}
                            their_wants={norm(x):x for x in skills_for(person,"want")}
                            common_want=next((their_wants[k] for k in my_wants if k in their_wants),None)
                            my_offer=next((x for x in skills_for(current,"offer") if norm(x) in their_wants),None)
                            if not common_want or not my_offer:
                                st.warning("To request a fair swap, add a skill you can teach that this student wants, and a skill they offer that you want.")
                            elif db.query(Exchange).filter(Exchange.sender_id==current.id,Exchange.receiver_id==person.id,Exchange.status.in_(["Pending","Accepted"])).first():
                                st.info("You already have an active request with this student.")
                            else:
                                db.add(Exchange(sender_id=current.id,receiver_id=person.id,skill_from_receiver=skill,skill_from_sender=my_offer,message=f"I'd love to learn {skill} and can teach {my_offer}.")); db.commit(); st.success("Exchange request sent!"); st.rerun()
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
                            st.warning("A two-way skill swap is needed. Update your profile or theirs before requesting.")
                        elif db.query(Exchange).filter(Exchange.sender_id==current.id,Exchange.receiver_id==person.id,Exchange.status.in_(["Pending","Accepted"])).first():
                            st.info("You already have an active request with this student.")
                        else:
                            db.add(Exchange(sender_id=current.id,receiver_id=person.id,skill_from_receiver=learn[0][0],skill_from_sender=teach[0][0],message=f"Let's exchange {learn[0][0]} for {teach[0][0]}.")); db.commit(); st.success("Request sent!"); st.rerun()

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
                                if st.button("Accept",key=f"accept_{ex.id}",type="primary",use_container_width=True): ex.status="Accepted"; db.commit(); st.rerun()
                            with y:
                                if st.button("Decline",key=f"decline_{ex.id}",use_container_width=True): ex.status="Rejected"; db.commit(); st.rerun()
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

    elif page == "My profile":
        st.subheader("👤 My student profile")
        if not current:
            st.info("Create your first profile from the Overview page.")
        else:
            with st.form("edit_profile"):
                name=st.text_input("Full name",value=current.name)
                university=st.text_input("University",value=current.university or "")
                bio=st.text_area("About you",value=current.bio or "",placeholder="What do you enjoy teaching? What are you hoping to learn?")
                offered=st.text_input("Skills you offer (comma-separated)",value=", ".join(skills_for(current,"offer")))
                wanted=st.text_input("Skills you want to learn (comma-separated)",value=", ".join(skills_for(current,"want")))
                save=st.form_submit_button("Save profile",type="primary",use_container_width=True)
                if save:
                    if not name.strip(): st.error("Name cannot be empty.")
                    else:
                        current.name=name.strip(); current.university=university.strip(); current.bio=bio.strip()
                        current.skills.clear()
                        current.skills.extend([Skill(name=x,kind="offer") for x in split_skills(offered)])
                        current.skills.extend([Skill(name=x,kind="want") for x in split_skills(wanted)])
                        db.commit(); st.success("Profile updated!"); st.rerun()
            st.caption(f"Account email: {current.email}")

    st.markdown("---")
    st.caption("SkillSwap · Learn together, grow together · AIRICE '26")

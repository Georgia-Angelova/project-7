
import streamlit as st
import sqlite3
import hashlib
import os
from datetime import datetime

# -----------------------------
# НАСТРОЙКИ
# -----------------------------

st.set_page_config(
    page_title="Електронна класна стая",
    page_icon="📚",
    layout="wide"
)

UPLOAD_FOLDER = "homeworks"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# -----------------------------
# БАЗА ДАННИ
# -----------------------------

conn = sqlite3.connect("school.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT,
    name TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    description TEXT,
    deadline TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    assignment_id INTEGER,
    filename TEXT,
    grade REAL,
    comment TEXT,
    submitted_at TEXT
)
""")

conn.commit()

# -----------------------------
# ПОТРЕБИТЕЛИ ПО ПОДРАЗБИРАНЕ
# -----------------------------

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def create_user(username, password, role, name):
    try:
        cursor.execute("""
        INSERT INTO users (username, password, role, name)
        VALUES (?, ?, ?, ?)
        """, (
            username,
            hash_password(password),
            role,
            name
        ))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


cursor.execute("SELECT id FROM users WHERE username = ?", ("teacher",))
if not cursor.fetchone():
    create_user("teacher", "teacher123", "teacher", "Учител")

# -----------------------------
# ВХОД
# -----------------------------

def login(username, password):
    cursor.execute("""
    SELECT id, username, role, name
    FROM users
    WHERE username = ? AND password = ?
    """, (username, hash_password(password)))

    return cursor.fetchone()


if "user" not in st.session_state:
    st.session_state.user = None


# -----------------------------
# ДИЗАЙН
# -----------------------------

st.markdown("""
<style>
.main {
    background-color: #f5f7fb;
}
h1 {
    color: #234b80;
}
.stButton button {
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# -----------------------------
# ЕКРАН ЗА ВХОД
# -----------------------------

if st.session_state.user is None:

    st.title("📚 Електронна класна стая")
    st.subheader("Добре дошли!")

    tab1, tab2 = st.tabs(["Вход", "Регистрация"])

    with tab1:
        username = st.text_input("Потребителско име")
        password = st.text_input("Парола", type="password")

        if st.button("Влез в системата"):
            user = login(username, password)

            if user:
                st.session_state.user = user
                st.rerun()
            else:
                st.error("Грешно потребителско име или парола!")

        st.info("Демо учител: teacher / teacher123")

    with tab2:
        name = st.text_input("Твоето име")
        new_username = st.text_input("Ново потребителско име")
        new_password = st.text_input(
            "Нова парола",
            type="password"
        )

        if st.button("Регистрирай се"):
            if name and new_username and len(new_password) >= 8:
                if create_user(
                    new_username,
                    new_password,
                    "student",
                    name
                ):
                    st.success("Регистрацията е успешна!")
                else:
                    st.error("Това потребителско име вече съществува.")
            else:
                st.warning("Попълни всички полета. Паролата трябва да е поне 8 символа.")

# -----------------------------
# СЛЕД ВХОД
# -----------------------------

else:

    user = st.session_state.user
    user_id, username, role, name = user

    st.sidebar.title("📚 Класна стая")
    st.sidebar.write(f"Здравей, {name}!")

    if st.sidebar.button("Изход"):
        st.session_state.user = None
        st.rerun()

    # =================================
    # УЧИТЕЛ
    # =================================

    if role == "teacher":

        st.title("👨‍🏫 Учителски панел")

        menu = st.sidebar.radio(
            "Навигация",
            [
                "Начало",
                "Създай домашно",
                "Предадени домашни",
                "Ученици",
                "Статистика"
            ]
        )

        # НАЧАЛО

        if menu == "Начало":

            st.subheader("Добре дошъл в учителския панел!")

            cursor.execute("SELECT COUNT(*) FROM users WHERE role='student'")
            students = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM assignments")
            assignments = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM submissions")
            submissions = cursor.fetchone()[0]

            c1, c2, c3 = st.columns(3)

            c1.metric("Ученици", students)
            c2.metric("Зададени домашни", assignments)
            c3.metric("Предадени работи", submissions)

        # СЪЗДАВАНЕ НА ДОМАШНО

        elif menu == "Създай домашно":

            st.subheader("➕ Създаване на домашна работа")

            title = st.text_input("Заглавие")
            description = st.text_area("Описание на задачата")
            deadline = st.date_input("Краен срок")

            if st.button("Публикувай домашното"):

                if title and description:

                    cursor.execute("""
                    INSERT INTO assignments
                    (title, description, deadline)
                    VALUES (?, ?, ?)
                    """, (
                        title,
                        description,
                        str(deadline)
                    ))

                    conn.commit()

                    st.success("Домашното е публикувано!")

                else:
                    st.warning("Попълни заглавие и описание.")

        # ПРЕДАДЕНИ ДОМАШНИ

        elif menu == "Предадени домашни":

            st.subheader("📥 Предадени домашни")

            cursor.execute("""
            SELECT
                submissions.id,
                users.name,
                assignments.title,
                submissions.filename,
                submissions.grade,
                submissions.comment,
                submissions.submitted_at
            FROM submissions
            JOIN users ON users.id = submissions.student_id
            JOIN assignments ON assignments.id = submissions.assignment_id
            ORDER BY submissions.id DESC
            """)

            rows = cursor.fetchall()

            for row in rows:

                sub_id, student, title, filename, grade, comment, date = row

                with st.expander(f"📄 {student} – {title}"):

                    st.write("Предадено на:", date)

                    path = os.path.join(UPLOAD_FOLDER, filename)

                    if os.path.isfile(path):
                        with open(path, "rb") as file:
                            st.download_button(
                                "Изтегли домашното",
                                file,
                                file_name=filename,
                                key=f"download_{sub_id}"
                            )
                    else:
                        st.error("Файлът не е намерен.")

                    new_grade = st.number_input(
                        "Оценка (от 2 до 6)",
                        min_value=2.0,
                        max_value=6.0,
                        step=0.5,
                        value=float(grade) if grade is not None else 2.0,
                        key=f"grade_{sub_id}"
                    )

                    new_comment = st.text_area(
                        "Коментар от учителя",
                        value=comment or "",
                        key=f"comment_{sub_id}"
                    )

                    if st.button(
                        "Запази оценката и коментара",
                        key=f"save_{sub_id}"
                    ):

                        cursor.execute("""
                        UPDATE submissions
                        SET grade=?, comment=?
                        WHERE id=?
                        """, (
                            new_grade,
                            new_comment,
                            sub_id
                        ))

                        conn.commit()

                        st.success("Оценката и коментарът са запазени!")
                        st.rerun()

        # УЧЕНИЦИ

        elif menu == "Ученици":

            st.subheader("👩‍🎓 Регистрирани ученици")

            cursor.execute("""
            SELECT id, name, username
            FROM users
            WHERE role='student'
            """)

            students = cursor.fetchall()

            for student in students:
                st.write(
                    f"👤 {student[1]} | Потребител: {student[2]}"
                )

        # СТАТИСТИКА

        elif menu == "Статистика":

            st.subheader("📊 Успеваемост на учениците")

            cursor.execute("""
            SELECT users.name, AVG(submissions.grade)
            FROM submissions
            JOIN users ON users.id = submissions.student_id
            WHERE submissions.grade IS NOT NULL
            GROUP BY users.id
            """)

            data = cursor.fetchall()

            if data:
                for student, average in data:
                    st.write(
                        f"**{student}** – Средна оценка: {average:.2f}"
                    )
            else:
                st.info("Все още няма поставени оценки.")

    # =================================
    # УЧЕНИК
    # =================================

    elif role == "student":

        st.title("👩‍🎓 Ученически панел")

        menu = st.sidebar.radio(
            "Навигация",
            [
                "Моите домашни",
                "Предай домашно",
                "Моите оценки"
            ]
        )

        # МОИТЕ ДОМАШНИ

        if menu == "Моите домашни":

            st.subheader("📚 Зададени домашни")

            cursor.execute("""
            SELECT id, title, description, deadline
            FROM assignments
            ORDER BY id DESC
            """)

            assignments = cursor.fetchall()

            for assignment in assignments:

                with st.expander(assignment[1]):

                    st.write(assignment[2])
                    st.write("Краен срок:", assignment[3])

        # ПРЕДАВАНЕ

        elif menu == "Предай домашно":

            st.subheader("📤 Качи домашното си")

            cursor.execute("""
            SELECT id, title
            FROM assignments
            """)

            assignments = cursor.fetchall()

            if assignments:

                selected = st.selectbox(
                    "Избери домашно",
                    assignments,
                    format_func=lambda x: x[1]
                )

                uploaded_file = st.file_uploader(
                    "Качи своята работа",
                    type=["pdf", "docx", "doc", "png", "jpg", "jpeg"]
                )

                if st.button("Предай домашното"):

                    if uploaded_file:

                        filename = (
                            f"{user_id}_{selected[0]}_"
                            f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_"
                            f"{os.path.basename(uploaded_file.name)}"
                        )

                        path = os.path.join(
                            UPLOAD_FOLDER,
                            filename
                        )

                        with open(path, "wb") as file:
                            file.write(uploaded_file.getbuffer())

                        cursor.execute("""
                        INSERT INTO submissions
                        (student_id, assignment_id, filename, submitted_at)
                        VALUES (?, ?, ?, ?)
                        """, (
                            user_id,
                            selected[0],
                            filename,
                            datetime.now().strftime("%d.%m.%Y %H:%M")
                        ))

                        conn.commit()

                        st.success("Домашното е предадено успешно!")

                    else:
                        st.warning("Моля, качи файл.")

            else:
                st.info("Все още няма зададени домашни.")

        # ОЦЕНКИ

        elif menu == "Моите оценки":

            st.subheader("📝 Моите оценки и коментари")

            cursor.execute("""
            SELECT
                assignments.title,
                submissions.grade,
                submissions.comment,
                submissions.submitted_at
            FROM submissions
            JOIN assignments ON assignments.id = submissions.assignment_id
            WHERE submissions.student_id = ?
            ORDER BY submissions.id DESC
            """, (user_id,))

            results = cursor.fetchall()

            if results:

                for title, grade, comment, date in results:

                    with st.expander(f"📘 {title}"):

                        st.write("Дата на предаване:", date)

                        if grade is not None:
                            st.metric("Твоята оценка", grade)
                        else:
                            st.info("Работата все още не е оценена.")

                        st.write("💬 Коментар от учителя:")

                        st.info(comment or "Все още няма коментар.")

# AI АСИСТЕНТ НА УЧИТЕЛЯ

def ai_assistant(question):

    client = OpenAI(
        api_key=st.secrets["OPENAI_API_KEY"]
    )

    response = client.responses.create(
        model="gpt-5.5",
        instructions="""
        Ти си AI помощник на български учител.
        Помагаш при създаване на уроци,
        тестове, домашни и проверка на ученически работи.
        Отговаряш на български език.
        Даваш конструктивни и полезни съвети.
        Не поставяш окончателни оценки вместо учителя.
        """,
        input=question
    )

    return response.output_text

            else:
                st.info("Все още нямаш предадени домашни.")


# -*- coding: utf-8 -*-
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from .models import Base, Question
import os

# SQLite veritabanı dosya yolu
DATABASE_URL = "sqlite:///./data/lugatoz.db"

# Engine oluştur
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}  # SQLite için gerekli
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Veritabanı bağlantısı için dependency"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_db():
    """Mevcut SQLite veritabanına yeni TarihTöz sütunlarını ve tek seferlik geçişleri güvenle uygula"""
    with engine.begin() as conn:
        result = conn.execute(text("PRAGMA table_info(questions)"))
        existing_columns = {row[1] for row in result.fetchall()}

        if "grade" not in existing_columns:
            conn.execute(text("ALTER TABLE questions ADD COLUMN grade VARCHAR(50)"))
            print("Migration: questions.grade eklendi")

        if "theme" not in existing_columns:
            conn.execute(text("ALTER TABLE questions ADD COLUMN theme VARCHAR(100)"))
            print("Migration: questions.theme eklendi")

        if "unacceptable_answers" not in existing_columns:
            conn.execute(text("ALTER TABLE questions ADD COLUMN unacceptable_answers TEXT"))
            # Mevcut acceptable_answers değerlerini geriye dönük koru
            if "acceptable_answers" in existing_columns:
                conn.execute(text(
                    "UPDATE questions SET unacceptable_answers = acceptable_answers "
                    "WHERE acceptable_answers IS NOT NULL AND unacceptable_answers IS NULL"
                ))
            print("Migration: questions.unacceptable_answers eklendi")

        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_questions_grade_theme ON questions (grade, theme)"
        ))

        # users tablosuna öğretmen kod yönetimi için yeni sütunlar (sorulara dokunulmaz)
        user_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()}
        if "class_label" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN class_label VARCHAR(50)"))
            print("Migration: users.class_label eklendi")
        if "needs_name" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN needs_name BOOLEAN DEFAULT 0"))
            print("Migration: users.needs_name eklendi")

        # Tek seferlik migrasyon: Eski LügaTöz kullanıcı hesaplarını ve liderlik tablosunu sıfırla
        # (Sorulara ve temalara KESİNLİKLE dokunulmaz!)
        migration_key = "reset_users_for_tarihtoz_v1"
        already_applied = conn.execute(
            text("SELECT 1 FROM system_migrations WHERE key = :k"),
            {"k": migration_key}
        ).fetchone()
        if not already_applied:
            conn.execute(text("DELETE FROM user_seen_questions"))
            conn.execute(text("DELETE FROM user_stats"))
            conn.execute(text("DELETE FROM users"))
            conn.execute(text(
                "UPDATE game_stats SET "
                "total_players = 0, "
                "total_sessions = 0, "
                "completed_sessions = 0, "
                "total_questions_answered = 0, "
                "total_correct_answers = 0, "
                "total_wrong_answers = 0"
            ))
            conn.execute(
                text("INSERT INTO system_migrations (key, applied_at) VALUES (:k, CURRENT_TIMESTAMP)"),
                {"k": migration_key}
            )
            print("Migration: eski kullanici hesaplari ve liderlik tablosu sifirlandi (sorular korundu)")

        # Tek seferlik migrasyon: Mevcut 'dunyanin_enleri' sorularını
        # 'genel_kultur' -> 'dunyanin_enleri' temasına kayıpsız taşı
        gk_migration_key = "migrate_dunyanin_enleri_to_genel_kultur_v1"
        gk_applied = conn.execute(
            text("SELECT 1 FROM system_migrations WHERE key = :k"),
            {"k": gk_migration_key}
        ).fetchone()
        if not gk_applied:
            moved_res = conn.execute(text(
                "UPDATE questions SET grade = 'genel_kultur', theme = 'dunyanin_enleri' "
                "WHERE grade = 'dunyanin_enleri'"
            ))
            conn.execute(text(
                "UPDATE user_seen_questions SET topic_key = 'genel_kultur:dunyanin_enleri' "
                "WHERE topic_key = 'dunyanin_enleri'"
            ))
            conn.execute(
                text("INSERT INTO system_migrations (key, applied_at) VALUES (:k, CURRENT_TIMESTAMP)"),
                {"k": gk_migration_key}
            )
            print(f"Migration: {moved_res.rowcount} Dunyanin Enleri sorusu Genel Kultur > 1. Dunyanin Enleri altina tasindi")


def init_db():
    """Veritabanını başlat, tabloları oluştur ve migrasyonu çalıştır"""
    os.makedirs("./data", exist_ok=True)

    Base.metadata.create_all(bind=engine)
    migrate_db()
    print("Veritabani tablolari hazir")

    # Varsayılan temaları ve boşsa örnek soruları oluştur
    from .curriculum import seed_default_themes
    db = SessionLocal()
    try:
        seed_default_themes(db)
        if db.query(Question).count() == 0:
            sample_questions = [
                # 5. Sınıf - 1. Birlikte Yaşamak
                Question(
                    question_text="Bir kişinin kendini başkasının yerine koyarak onun duygu ve düşüncelerini anlamaya çalışmasına ne denir?",
                    correct_answer="Empati",
                    unacceptable_answers="duygudaşlık, empati kurmak",
                    acceptable_answers="duygudaşlık, empati kurmak",
                    grade="5",
                    theme="birlikte_yasamak",
                ),
                Question(
                    question_text="İnsanların bir arada yaşarken ortak amaçlarla oluşturdukları, kuralları olan en az iki kişilik topluluklara ne ad verilir?",
                    correct_answer="Grup",
                    unacceptable_answers="topluluk",
                    acceptable_answers="topluluk",
                    grade="5",
                    theme="birlikte_yasamak",
                ),
                Question(
                    question_text="Bireyin içinde yer aldığı gruplarda üstlendiği görev ve sorumluluklara ne denir?",
                    correct_answer="Rol",
                    unacceptable_answers="görev, sosyal rol",
                    acceptable_answers="görev, sosyal rol",
                    grade="5",
                    theme="birlikte_yasamak",
                ),
                Question(
                    question_text="Toplumda yardımlaşma ve dayanışma amacıyla gönüllü olarak kurulan kuruluşlara ne ad verilir?",
                    correct_answer="Sivil Toplum Kuruluşu",
                    unacceptable_answers="STK, vakıf, dernek",
                    acceptable_answers="STK, vakıf, dernek",
                    grade="5",
                    theme="birlikte_yasamak",
                ),
                # 8. Sınıf - 1. Bir Kahraman Doğuyor
                Question(
                    question_text="Mustafa Kemal'in 1881 yılında dünyaya geldiği Osmanlı şehri hangisidir?",
                    correct_answer="Selanik",
                    unacceptable_answers="selanik şehri",
                    acceptable_answers="selanik şehri",
                    grade="8",
                    theme="bir_kahraman_doguyor",
                ),
                Question(
                    question_text="Mustafa Kemal'e 'Kemal' adının verildiği okul hangisidir?",
                    correct_answer="Selanik Askerî Rüştiyesi",
                    unacceptable_answers="askeri rüştiye, selanik askeri rüştiyesi",
                    acceptable_answers="askeri rüştiye, selanik askeri rüştiyesi",
                    grade="8",
                    theme="bir_kahraman_doguyor",
                ),
                Question(
                    question_text="Mustafa Kemal'in ilk görev yeri olan ve 5. Ordu'nun bulunduğu şehir hangisidir?",
                    correct_answer="Şam",
                    unacceptable_answers="suriye, şam şehri",
                    acceptable_answers="suriye, şam şehri",
                    grade="8",
                    theme="bir_kahraman_doguyor",
                ),
                Question(
                    question_text="1789 yılında gerçekleşerek milliyetçilik akımının dünyaya yayılmasına yol açan büyük tarihî olay hangisidir?",
                    correct_answer="Fransız İhtilali",
                    unacceptable_answers="fransız devrimi",
                    acceptable_answers="fransız devrimi",
                    grade="8",
                    theme="bir_kahraman_doguyor",
                ),
                # Genel Kültür - 1. Dünyanın Enleri
                Question(
                    question_text="Dünyanın yüz ölçümü bakımından en büyük okyanusu hangisidir?",
                    correct_answer="Pasifik Okyanusu",
                    unacceptable_answers="Büyük Okyanus, pasifik",
                    acceptable_answers="Büyük Okyanus, pasifik",
                    grade="genel_kultur",
                    theme="dunyanin_enleri",
                ),
                Question(
                    question_text="Dünyanın deniz seviyesinden en yüksek dağı hangisidir?",
                    correct_answer="Everest Dağı",
                    unacceptable_answers="Everest, Everest Tepesi",
                    acceptable_answers="Everest, Everest Tepesi",
                    grade="genel_kultur",
                    theme="dunyanin_enleri",
                ),
                Question(
                    question_text="Dünyanın yüz ölçümü en büyük kıtası hangisidir?",
                    correct_answer="Asya",
                    unacceptable_answers="Asya Kıtası",
                    acceptable_answers="Asya Kıtası",
                    grade="genel_kultur",
                    theme="dunyanin_enleri",
                ),
                Question(
                    question_text="Dünyanın en büyük sıcak çölü hangisidir?",
                    correct_answer="Sahra Çölü",
                    unacceptable_answers="Sahra, Büyük Sahra",
                    acceptable_answers="Sahra, Büyük Sahra",
                    grade="genel_kultur",
                    theme="dunyanin_enleri",
                ),
            ]
            db.add_all(sample_questions)
            db.commit()
            print(f"{len(sample_questions)} ornek TarihToz sorusu eklendi")
    finally:
        db.close()

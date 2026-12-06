# -*- coding: utf-8 -*-
"""User authentication, teacher-issued unique student codes, and stats management"""
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from .models import User, UserStats, generate_user_id
from datetime import datetime
from typing import Optional, Dict, List, Tuple


def _allocate_unique_code(db: Session, max_attempts: int = 200) -> Optional[int]:
    """Allocate a cryptographically random 6-digit student code unused in DB."""
    for _ in range(max_attempts):
        code = generate_user_id()
        if not db.query(User.id).filter(User.user_id == code).first():
            return code
    return None


def create_user(
    db: Session,
    username: Optional[str] = None,
    class_label: Optional[str] = None,
    needs_name: bool = False
) -> Optional[User]:
    """Create a new student account with a guaranteed-unique 6-digit code."""
    clean_class = class_label.strip()[:50] if class_label and class_label.strip() else None

    if not needs_name:
        if not username or not username.strip():
            return None
        clean_name = " ".join(username.strip().split())
        existing = (
            db.query(User)
            .filter(func.lower(User.username) == clean_name.lower())
            .first()
        )
        if existing:
            return None
    else:
        clean_name = None

    for _ in range(10):
        user_id = _allocate_unique_code(db)
        if user_id is None:
            return None

        final_username = clean_name if not needs_name else f"Öğrenci #{user_id}"
        user = User(
            user_id=user_id,
            username=final_username,
            class_label=clean_class,
            needs_name=needs_name,
            created_at=datetime.utcnow(),
            last_login=datetime.utcnow(),
            is_active=True
        )
        db.add(user)
        db.add(UserStats(user_id=user_id))
        try:
            db.commit()
            db.refresh(user)
            return user
        except IntegrityError:
            db.rollback()
            # If collision was on username, stop retrying
            if not needs_name:
                existing = (
                    db.query(User)
                    .filter(func.lower(User.username) == clean_name.lower())
                    .first()
                )
                if existing:
                    return None
            continue

    return None


def create_student_codes_bulk(
    db: Session,
    count: Optional[int] = None,
    names: Optional[List[str]] = None,
    class_label: Optional[str] = None
) -> Tuple[List[User], List[str]]:
    """
    Create multiple unique 6-digit student codes.
    - If `names` is provided: creates named accounts (needs_name=False), returning skipped error messages.
    - If `count` is provided: creates `count` unnamed codes (needs_name=True) for students to claim on first login.
    """
    created: List[User] = []
    skipped: List[str] = []

    if names is not None:
        seen_batch = set()
        for raw in names:
            clean = " ".join(raw.strip().split())
            if not clean:
                continue
            if len(clean) < 2 or len(clean) > 50:
                skipped.append(f'"{clean}" (2-50 karakter olmalı)')
                continue
            low = clean.lower()
            if low in seen_batch:
                skipped.append(f'"{clean}" (listede tekrar ediyor)')
                continue
            seen_batch.add(low)

            user = create_user(db, username=clean, class_label=class_label, needs_name=False)
            if user:
                created.append(user)
            else:
                skipped.append(f'"{clean}" (zaten kayıtlı)')
    elif count is not None:
        safe_count = max(1, min(int(count), 100))
        for _ in range(safe_count):
            user = create_user(db, username=None, class_label=class_label, needs_name=True)
            if user:
                created.append(user)

    return created, skipped


def claim_student_name(db: Session, user_id: int, new_username: str) -> Tuple[bool, str]:
    """Allow an unnamed teacher-issued code to claim its student name once on first login."""
    user = get_user_by_id(db, user_id)
    if not user:
        return False, "Kullanıcı bulunamadı!"

    if not user.needs_name:
        return False, "Bu kodun öğrenci adı zaten belirlenmiş!"

    clean = " ".join(new_username.strip().split())
    if len(clean) < 2 or len(clean) > 50:
        return False, "Adınız en az 2, en fazla 50 karakter olmalıdır!"

    existing = (
        db.query(User)
        .filter(func.lower(User.username) == clean.lower(), User.user_id != user_id)
        .first()
    )
    if existing:
        return False, "Bu isim başka bir öğrenci tarafından kullanılıyor! Lütfen soyadınızın baş harfini ekleyerek deneyin."

    user.username = clean
    user.needs_name = False
    user.last_login = datetime.utcnow()
    db.commit()
    return True, clean


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    """Get user by user_id"""
    return db.query(User).filter(User.user_id == user_id).first()


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    """Get user by username"""
    return db.query(User).filter(func.lower(User.username) == username.strip().lower()).first()


def update_username(db: Session, user_id: int, new_username: str) -> bool:
    """Update user's username"""
    clean = " ".join(new_username.strip().split())
    existing = (
        db.query(User)
        .filter(func.lower(User.username) == clean.lower(), User.user_id != user_id)
        .first()
    )
    if existing:
        return False

    user = get_user_by_id(db, user_id)
    if not user:
        return False

    user.username = clean
    user.needs_name = False
    db.commit()
    return True


def update_last_login(db: Session, user_id: int):
    """Update user's last login time"""
    user = get_user_by_id(db, user_id)
    if user:
        user.last_login = datetime.utcnow()
        db.commit()


def get_user_stats(db: Session, user_id: int) -> Optional[UserStats]:
    """Get user statistics - creates if doesn't exist"""
    stats = db.query(UserStats).filter(UserStats.user_id == user_id).first()

    if not stats:
        user = db.query(User).filter(User.user_id == user_id).first()
        if user:
            stats = UserStats(user_id=user_id)
            db.add(stats)
            db.commit()
            db.refresh(stats)

    return stats


def get_leaderboard(db: Session, limit: int = 100) -> list:
    """Get global leaderboard sorted by total score (excludes unclaimed empty codes)"""
    users = (
        db.query(User)
        .join(UserStats)
        .filter(User.needs_name == False, UserStats.total_games_played > 0)
        .order_by(UserStats.total_score.desc())
        .limit(limit)
        .all()
    )

    leaderboard = []
    for user in users:
        leaderboard.append({
            'user_id': user.user_id,
            'username': user.username,
            'class_label': user.class_label,
            'total_score': user.stats.total_score,
            'games_played': user.stats.total_games_played,
            'games_won': user.stats.total_games_won,
            'highest_score': user.stats.highest_score,
            'correct_answers': user.stats.total_correct_answers,
            'total_questions': user.stats.total_questions_answered
        })

    return leaderboard


def update_user_stats_after_game(db: Session, user_id: int, game_data: Dict):
    """Update user stats after a game completes"""
    stats = get_user_stats(db, user_id)
    if not stats:
        return

    stats.total_games_played += 1
    if game_data.get('won', False):
        stats.total_games_won += 1

    score = game_data.get('score', 0)
    stats.total_score += score
    if score > stats.highest_score:
        stats.highest_score = score

    correct = game_data.get('correct_answers', 0)
    wrong = game_data.get('wrong_answers', 0)
    stats.total_correct_answers += correct
    stats.total_wrong_answers += wrong
    stats.total_questions_answered += (correct + wrong)

    stats.total_players_deceived += game_data.get('players_deceived', 0)
    stats.total_times_deceived += game_data.get('times_deceived', 0)

    stats.last_updated = datetime.utcnow()
    db.commit()

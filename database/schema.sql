create table if not exists public.quiz_attempts (
    quiz_id text primary key check (quiz_id ~ '^[a-f0-9]{32}$'),
    student_id text not null check (student_id ~ '^[a-f0-9]{32}$'),
    document_id text not null check (document_id ~ '^[a-f0-9]{32}$'),
    filename text not null,
    chapter_id text not null,
    chapter_title text not null,
    question_count smallint not null check (question_count > 0),
    correct_answers smallint not null check (
        correct_answers >= 0 and correct_answers <= question_count
    ),
    score_percent numeric(5, 2) not null check (
        score_percent >= 0 and score_percent <= 100
    ),
    check (
        score_percent = round(correct_answers * 100.0 / question_count, 2)
    ),
    created_at timestamptz not null default now()
);

create index if not exists quiz_attempts_student_created_at_idx
    on public.quiz_attempts (student_id, created_at desc);

alter table public.quiz_attempts enable row level security;

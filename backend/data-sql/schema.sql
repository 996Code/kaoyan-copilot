-- 表结构（建表 + 索引）
-- 由 scripts/export_data_sql.py 从 SQLAlchemy 模型生成（与后端代码同源）
-- IF NOT EXISTS：已有库上重跑不报错。

CREATE TABLE IF NOT EXISTS knowledge_cards (
	id SERIAL NOT NULL, 
	subject_code VARCHAR(16) NOT NULL, 
	module_name VARCHAR(32) NOT NULL, 
	category VARCHAR(64) NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	back TEXT NOT NULL, 
	sort INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_knowledge_cards_category ON knowledge_cards (category);

CREATE INDEX IF NOT EXISTS ix_knowledge_cards_subject_code ON knowledge_cards (subject_code);

CREATE TABLE IF NOT EXISTS subjects (
	id SERIAL NOT NULL, 
	code VARCHAR(16) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	track VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE IF NOT EXISTS system_settings (
	key VARCHAR(64) NOT NULL, 
	value TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE IF NOT EXISTS users (
	id SERIAL NOT NULL, 
	username VARCHAR(32) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	is_admin BOOLEAN NOT NULL, 
	token_version INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username);

CREATE TABLE IF NOT EXISTS words (
	id SERIAL NOT NULL, 
	headword VARCHAR(64) NOT NULL, 
	phonetic VARCHAR(128), 
	definition TEXT, 
	tags JSONB, 
	freq_rank INTEGER, 
	exam_count INTEGER, 
	cefer VARCHAR(8), 
	examples JSONB, 
	en2_freq JSONB, 
	source VARCHAR(64), 
	raw JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (headword, source)
);

CREATE INDEX IF NOT EXISTS ix_words_headword ON words (headword);

CREATE TABLE IF NOT EXISTS modules (
	id SERIAL NOT NULL, 
	subject_id INTEGER NOT NULL, 
	code VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	sort INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(subject_id) REFERENCES subjects (id)
);

CREATE TABLE IF NOT EXISTS papers (
	id SERIAL NOT NULL, 
	subject_id INTEGER NOT NULL, 
	year INTEGER NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	total_score NUMERIC(5, 1), 
	duration_minutes INTEGER NOT NULL, 
	source VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(subject_id) REFERENCES subjects (id)
);

CREATE TABLE IF NOT EXISTS review_cards (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	card_type VARCHAR(16) NOT NULL, 
	ref_id INTEGER NOT NULL, 
	due TIMESTAMP WITH TIME ZONE NOT NULL, 
	state INTEGER NOT NULL, 
	step INTEGER NOT NULL, 
	stability DOUBLE PRECISION, 
	difficulty DOUBLE PRECISION, 
	last_review TIMESTAMP WITH TIME ZONE, 
	reps INTEGER NOT NULL, 
	lapses INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, card_type, ref_id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX IF NOT EXISTS ix_review_cards_user_id ON review_cards (user_id);

CREATE TABLE IF NOT EXISTS study_goals (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	track VARCHAR(16) NOT NULL, 
	subject_code VARCHAR(32) NOT NULL, 
	target_score NUMERIC(5, 1) NOT NULL, 
	target_label VARCHAR(256), 
	analysis JSONB, 
	analysis_at VARCHAR(32), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, track, subject_code), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX IF NOT EXISTS ix_study_goals_user_id ON study_goals (user_id);

CREATE TABLE IF NOT EXISTS exam_records (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	paper_id INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	duration_minutes INTEGER NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deadline_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	overtime BOOLEAN NOT NULL, 
	objective_score NUMERIC(6, 1), 
	objective_total NUMERIC(6, 1), 
	grading_status VARCHAR(16) NOT NULL, 
	subjective_score NUMERIC(6, 1), 
	subjective_total NUMERIC(6, 1), 
	chosen_units JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(paper_id) REFERENCES papers (id)
);

CREATE INDEX IF NOT EXISTS ix_exam_records_user_id ON exam_records (user_id);

CREATE TABLE IF NOT EXISTS knowledge_points (
	id SERIAL NOT NULL, 
	module_id INTEGER NOT NULL, 
	parent_id INTEGER, 
	code VARCHAR(64) NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	description TEXT, 
	sort INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(module_id) REFERENCES modules (id), 
	FOREIGN KEY(parent_id) REFERENCES knowledge_points (id)
);

CREATE TABLE IF NOT EXISTS paper_gen_jobs (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	subject_code VARCHAR(16) NOT NULL, 
	params JSONB NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	progress INTEGER NOT NULL, 
	stage VARCHAR(128), 
	error TEXT, 
	paper_id INTEGER, 
	question_count INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(paper_id) REFERENCES papers (id)
);

CREATE INDEX IF NOT EXISTS ix_paper_gen_jobs_user_id ON paper_gen_jobs (user_id);

CREATE TABLE IF NOT EXISTS paper_sections (
	id SERIAL NOT NULL, 
	paper_id INTEGER NOT NULL, 
	module_id INTEGER NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	sort INTEGER NOT NULL, 
	score_subtotal NUMERIC(5, 1), 
	suggested_minutes INTEGER, 
	instructions TEXT, 
	choose_count INTEGER, 
	choice_note TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(paper_id) REFERENCES papers (id), 
	FOREIGN KEY(module_id) REFERENCES modules (id)
);

CREATE TABLE IF NOT EXISTS question_groups (
	id SERIAL NOT NULL, 
	module_id INTEGER NOT NULL, 
	year INTEGER, 
	title VARCHAR(128), 
	material TEXT, 
	material_format VARCHAR(16) NOT NULL, 
	material_image VARCHAR(256), 
	options JSONB, 
	extra JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(module_id) REFERENCES modules (id)
);

CREATE TABLE IF NOT EXISTS review_logs (
	id SERIAL NOT NULL, 
	card_id INTEGER NOT NULL, 
	rating INTEGER NOT NULL, 
	source VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(card_id) REFERENCES review_cards (id)
);

CREATE TABLE IF NOT EXISTS questions (
	id SERIAL NOT NULL, 
	module_id INTEGER NOT NULL, 
	group_id INTEGER, 
	qtype VARCHAR(32) NOT NULL, 
	number INTEGER, 
	stem TEXT NOT NULL, 
	stem_format VARCHAR(16) NOT NULL, 
	options JSONB, 
	answer JSONB, 
	analysis TEXT, 
	structured_analysis JSONB, 
	score NUMERIC(5, 1), 
	difficulty INTEGER, 
	year INTEGER, 
	source_note VARCHAR(128), 
	image_path VARCHAR(256), 
	raw JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(module_id) REFERENCES modules (id), 
	FOREIGN KEY(group_id) REFERENCES question_groups (id)
);

CREATE TABLE IF NOT EXISTS ai_cache (
	id SERIAL NOT NULL, 
	question_id INTEGER NOT NULL, 
	kind VARCHAR(16) NOT NULL, 
	context_hash VARCHAR(64) NOT NULL, 
	model VARCHAR(64), 
	response_text TEXT, 
	response_json JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (question_id, kind, context_hash), 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);

CREATE TABLE IF NOT EXISTS answer_records (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	exam_id INTEGER, 
	question_id INTEGER NOT NULL, 
	answer JSONB, 
	is_correct BOOLEAN, 
	score NUMERIC(5, 1), 
	source VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (exam_id, question_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(exam_id) REFERENCES exam_records (id), 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);

CREATE INDEX IF NOT EXISTS ix_answer_records_user_id ON answer_records (user_id);

CREATE TABLE IF NOT EXISTS favorite_questions (
	user_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (user_id, question_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);

CREATE TABLE IF NOT EXISTS paper_questions (
	id SERIAL NOT NULL, 
	section_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	group_id INTEGER, 
	sort INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (section_id, question_id), 
	FOREIGN KEY(section_id) REFERENCES paper_sections (id), 
	FOREIGN KEY(question_id) REFERENCES questions (id), 
	FOREIGN KEY(group_id) REFERENCES question_groups (id)
);

CREATE TABLE IF NOT EXISTS question_knowledge_point (
	question_id INTEGER NOT NULL, 
	knowledge_point_id INTEGER NOT NULL, 
	PRIMARY KEY (question_id, knowledge_point_id), 
	FOREIGN KEY(question_id) REFERENCES questions (id), 
	FOREIGN KEY(knowledge_point_id) REFERENCES knowledge_points (id)
);

CREATE TABLE IF NOT EXISTS wrong_items (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	wrong_count INTEGER NOT NULL, 
	mastered BOOLEAN NOT NULL, 
	last_wrong_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, question_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);

CREATE INDEX IF NOT EXISTS ix_wrong_items_user_id ON wrong_items (user_id);

"""
HSC Academic Management System — Python Flask Backend
Moinuddin Adarsha Mohila College, Sylhet

Run:
    pip install flask flask-cors
    python app.py

The server starts at http://localhost:5000
Open the HTML file served at http://localhost:5000/
"""

import json
import os
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, abort
from flask_cors import CORS

# ─────────────────────────────────────────────
# App Setup
# ─────────────────────────────────────────────
app = Flask(__name__, static_folder='static')
CORS(app)  # Allow cross-origin for HTML file opened directly in browser

# ─────────────────────────────────────────────
# File-based "Database"
# All data stored as JSON files in ./data/
# ─────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
STUDENTS_FILE = os.path.join(DATA_DIR, 'students.json')
MARKS_FILE    = os.path.join(DATA_DIR, 'marks.json')
SETTINGS_FILE = os.path.join(DATA_DIR, 'settings.json')

os.makedirs(DATA_DIR, exist_ok=True)


def _read(path: str, default):
    """Read JSON file; return default if missing or corrupt."""
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except (json.JSONDecodeError, IOError):
        pass
    return default


def _write(path: str, data):
    """Write data to JSON file atomically."""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ─────────────────────────────────────────────
# Serve the HTML frontend
# ─────────────────────────────────────────────
@app.route('/')
def index():
    """Serve the main HTML file."""
    html_path = os.path.join(os.path.dirname(__file__), 'index.html')
    if not os.path.exists(html_path):
        abort(404, description='index.html not found in the same folder as app.py')
    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()
    # Inject API mode flag so the frontend JS knows to use the backend
    inject = '<script>window.USE_API = true; window.API_BASE = "";</script>'
    html = html.replace('</head>', inject + '\n</head>', 1)
    from flask import Response
    return Response(html, mimetype='text/html')


# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────
ADMIN_UID = 'admin'
ADMIN_PW  = 'admin1234'

@app.route('/api/login', methods=['POST'])
def login():
    """Validate admin credentials."""
    body = request.get_json(force=True, silent=True) or {}
    if body.get('uid') == ADMIN_UID and body.get('pw') == ADMIN_PW:
        return jsonify({'ok': True, 'message': 'Login successful'})
    return jsonify({'ok': False, 'message': 'Invalid User ID or Password'}), 401


# ─────────────────────────────────────────────
# STUDENTS  (/api/students)
# ─────────────────────────────────────────────
@app.route('/api/students', methods=['GET'])
def get_students():
    """Return all students, with optional filters."""
    students = _read(STUDENTS_FILE, [])
    cls   = request.args.get('cls')
    group = request.args.get('group')
    q     = (request.args.get('q') or '').lower()

    if cls:
        students = [s for s in students if s.get('cls') == cls]
    if group:
        students = [s for s in students if s.get('group') == group]
    if q:
        students = [s for s in students
                    if q in s.get('name', '').lower() or q in s.get('roll', '').lower()]

    return jsonify({'ok': True, 'data': students})


@app.route('/api/students', methods=['POST'])
def add_student():
    """Add a new student."""
    students = _read(STUDENTS_FILE, [])
    body = request.get_json(force=True, silent=True) or {}

    # Validation
    required = ['name', 'roll', 'cls', 'group']
    for field in required:
        if not body.get(field):
            return jsonify({'ok': False, 'message': f'Field "{field}" is required'}), 400

    # Duplicate roll check
    if any(s['roll'] == body['roll'] for s in students):
        return jsonify({'ok': False, 'message': 'A student with this roll number already exists'}), 409

    student = {
        'id':        str(int(datetime.utcnow().timestamp() * 1000)),
        'name':      body.get('name', ''),
        'roll':      body.get('roll', ''),
        'reg':       body.get('reg', ''),
        'cls':       body.get('cls', ''),
        'group':     body.get('group', ''),
        'section':   body.get('section', ''),
        'father':    body.get('father', ''),
        'mother':    body.get('mother', ''),
        'dob':       body.get('dob', ''),
        'phone':     body.get('phone', ''),
        'religion':  body.get('religion', ''),
        'year':      body.get('year', ''),
        'photo':     body.get('photo', ''),   # base64 data URL
        'createdAt': datetime.utcnow().strftime('%d/%m/%Y'),
    }
    students.append(student)
    _write(STUDENTS_FILE, students)
    return jsonify({'ok': True, 'data': student}), 201


@app.route('/api/students/<sid>', methods=['GET'])
def get_student(sid):
    """Get a single student by ID."""
    students = _read(STUDENTS_FILE, [])
    student = next((s for s in students if s['id'] == sid), None)
    if not student:
        return jsonify({'ok': False, 'message': 'Student not found'}), 404
    return jsonify({'ok': True, 'data': student})


@app.route('/api/students/<sid>', methods=['PUT'])
def update_student(sid):
    """Update student fields (except id)."""
    students = _read(STUDENTS_FILE, [])
    idx = next((i for i, s in enumerate(students) if s['id'] == sid), None)
    if idx is None:
        return jsonify({'ok': False, 'message': 'Student not found'}), 404

    body = request.get_json(force=True, silent=True) or {}
    allowed = ['name','roll','reg','cls','group','section','father','mother',
               'dob','phone','religion','year','photo']
    for key in allowed:
        if key in body:
            students[idx][key] = body[key]

    _write(STUDENTS_FILE, students)
    return jsonify({'ok': True, 'data': students[idx]})


@app.route('/api/students/<sid>', methods=['DELETE'])
def delete_student(sid):
    """Delete a student and their marks."""
    students = _read(STUDENTS_FILE, [])
    orig_len = len(students)
    students = [s for s in students if s['id'] != sid]
    if len(students) == orig_len:
        return jsonify({'ok': False, 'message': 'Student not found'}), 404

    _write(STUDENTS_FILE, students)

    # Also remove marks
    marks = _read(MARKS_FILE, {})
    marks.pop(sid, None)
    _write(MARKS_FILE, marks)

    return jsonify({'ok': True, 'message': 'Student deleted'})


# ─────────────────────────────────────────────
# MARKS  (/api/marks)
# ─────────────────────────────────────────────
@app.route('/api/marks', methods=['GET'])
def get_all_marks():
    """Return entire marks store."""
    marks = _read(MARKS_FILE, {})
    return jsonify({'ok': True, 'data': marks})


@app.route('/api/marks/<sid>', methods=['GET'])
def get_marks(sid):
    """Return marks for a specific student."""
    marks = _read(MARKS_FILE, {})
    return jsonify({'ok': True, 'data': marks.get(sid, {})})


@app.route('/api/marks/<sid>', methods=['POST'])
def save_marks(sid):
    """
    Save marks for a student for a specific exam.
    Body: { examType: str, marks: { subjectCode: { cq, mcq, prac, ey, cqMax, mcqMax } } }
    """
    body = request.get_json(force=True, silent=True) or {}
    exam_type = body.get('examType')
    subject_marks = body.get('marks', {})

    if not exam_type:
        return jsonify({'ok': False, 'message': 'examType is required'}), 400

    # Verify student exists
    students = _read(STUDENTS_FILE, [])
    if not any(s['id'] == sid for s in students):
        return jsonify({'ok': False, 'message': 'Student not found'}), 404

    marks = _read(MARKS_FILE, {})
    if sid not in marks:
        marks[sid] = {}
    marks[sid][exam_type] = subject_marks

    _write(MARKS_FILE, marks)
    return jsonify({'ok': True, 'message': 'Marks saved successfully'})


@app.route('/api/marks/<sid>', methods=['DELETE'])
def delete_all_marks(sid):
    """Delete all marks for a specific student."""
    marks = _read(MARKS_FILE, {})
    marks.pop(sid, None)
    _write(MARKS_FILE, marks)
    return jsonify({'ok': True, 'message': 'All marks deleted for student'})


@app.route('/api/marks/<sid>/<exam_type>', methods=['DELETE'])
def delete_marks(sid, exam_type):
    """Delete marks for a specific student and exam."""
    marks = _read(MARKS_FILE, {})
    if sid in marks and exam_type in marks[sid]:
        del marks[sid][exam_type]
        _write(MARKS_FILE, marks)
        return jsonify({'ok': True, 'message': 'Marks deleted'})
    return jsonify({'ok': False, 'message': 'Marks not found'}), 404


# ─────────────────────────────────────────────
# DASHBOARD STATS  (/api/stats)
# ─────────────────────────────────────────────
@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Return summary statistics for the dashboard."""
    students = _read(STUDENTS_FILE, [])
    marks    = _read(MARKS_FILE, {})

    stats = {
        'total':      len(students),
        'classXI':    sum(1 for s in students if s.get('cls') == 'Class-XI'),
        'classXII':   sum(1 for s in students if s.get('cls') == 'Class-XII'),
        'science':    sum(1 for s in students if s.get('group') == 'Science'),
        'humanities': sum(1 for s in students if s.get('group') == 'Humanities'),
        'business':   sum(1 for s in students if s.get('group') == 'Business'),
        'withResults':len(marks),
        'withPhotos': sum(1 for s in students if s.get('photo')),
    }
    return jsonify({'ok': True, 'data': stats})


# ─────────────────────────────────────────────
# SETTINGS  (/api/settings)
# ─────────────────────────────────────────────
@app.route('/api/settings', methods=['GET'])
def get_settings():
    """Return saved settings (e.g. custom logo)."""
    settings = _read(SETTINGS_FILE, {})
    return jsonify({'ok': True, 'data': settings})


@app.route('/api/settings', methods=['POST'])
def save_settings():
    """Save settings. Body: { logo: base64, ... }"""
    body = request.get_json(force=True, silent=True) or {}
    settings = _read(SETTINGS_FILE, {})
    settings.update(body)
    _write(SETTINGS_FILE, settings)
    return jsonify({'ok': True, 'message': 'Settings saved'})


# ─────────────────────────────────────────────
# EXPORT  (/api/export)
# ─────────────────────────────────────────────
@app.route('/api/export/csv', methods=['GET'])
def export_csv():
    """
    Export results as CSV.
    Query params: cls, group, examType
    """
    import io
    import csv

    students = _read(STUDENTS_FILE, [])
    marks    = _read(MARKS_FILE, {})

    cls_filter   = request.args.get('cls', '')
    group_filter = request.args.get('group', '')
    exam_filter  = request.args.get('examType', '')

    if cls_filter:
        students = [s for s in students if s.get('cls') == cls_filter]
    if group_filter:
        students = [s for s in students if s.get('group') == group_filter]

    output = io.StringIO()
    writer = csv.writer(output)

    # Grading helper
    def grade_letter(total):
        if total >= 80: return 'A+', 5.0
        if total >= 70: return 'A',  4.0
        if total >= 60: return 'A-', 3.5
        if total >= 50: return 'B',  3.0
        if total >= 40: return 'C',  2.0
        if total >= 33: return 'D',  1.0
        return 'F', 0.0

    groups  = [group_filter] if group_filter else ['Science', 'Humanities', 'Business']
    classes = [cls_filter]   if cls_filter   else ['Class-XI', 'Class-XII']

    SUBS = {
        'Science': [
            {'name': 'Bangla 1st Paper',      'code': '101', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Bangla 2nd Paper',      'code': '102', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'English 1st Paper',     'code': '107', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'English 2nd Paper',     'code': '108', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'ICT',                   'code': '275', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Physics 1st Paper',     'code': '174', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Physics 2nd Paper',     'code': '175', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Chemistry 1st Paper',   'code': '176', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Chemistry 2nd Paper',   'code': '177', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Biology 1st Paper',     'code': '178', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Biology 2nd Paper',     'code': '179', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Higher Math 1st Paper', 'code': '265', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
            {'name': 'Higher Math 2nd Paper', 'code': '266', 'hasPrac': True,  'cqMax': 50, 'mcqMax': 25},
        ],
        'Humanities': [
            {'name': 'Bangla 1st Paper',         'code': '101', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Bangla 2nd Paper',         'code': '102', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'English 1st Paper',        'code': '107', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'English 2nd Paper',        'code': '108', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'ICT',                      'code': '275', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Civics & Good Governance 1st', 'code': '269', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Civics & Good Governance 2nd', 'code': '270', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'History',                  'code': '304', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Economics 1st Paper',      'code': '109', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Economics 2nd Paper',      'code': '110', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Sociology',                'code': '116', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Social Work 1st Paper',    'code': '271', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Social Work 2nd Paper',    'code': '272', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Logic 1st Paper',          'code': '121', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Logic 2nd Paper',          'code': '122', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Islamic History & Culture','code': '267', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Optional Subject',         'code': '111', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
        ],
        'Business': [
            {'name': 'Bangla 1st Paper',              'code': '101', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Bangla 2nd Paper',              'code': '102', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'English 1st Paper',             'code': '107', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'English 2nd Paper',             'code': '108', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'ICT',                           'code': '275', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Accounting 1st Paper',          'code': '253', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Accounting 2nd Paper',          'code': '254', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Business Org. & Mgmt 1st',      'code': '277', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Business Org. & Mgmt 2nd',      'code': '278', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Finance, Banking & Insurance 1st', 'code': '292', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Finance, Banking & Insurance 2nd', 'code': '293', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Production Mgmt & Marketing 1st',  'code': '294', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
            {'name': 'Production Mgmt & Marketing 2nd',  'code': '295', 'hasPrac': False, 'cqMax': 70, 'mcqMax': 30},
        ],
    }

    for g in groups:
        for c in classes:
            grp_students = [s for s in students if s.get('group') == g and s.get('cls') == c]
            if not grp_students:
                continue
            subs = SUBS.get(g, [])

            writer.writerow([f'{g} Group — {c}'])
            header = ['#', 'Name', 'Roll Number', 'Registration']
            for sub in subs:
                nm = sub['name']
                header += [f'{nm} (CQ)', f'{nm} (MCQ)', f'{nm} (PR)' if sub['hasPrac'] else f'{nm} (—)']
            header += ['Total Marks', 'GPA', 'Result']
            writer.writerow(header)

            for i, stu in enumerate(grp_students, 1):
                sid = stu['id']
                exam_keys = list(marks.get(sid, {}).keys())
                tgt = exam_filter or (exam_keys[-1] if exam_keys else None)
                stu_marks = marks.get(sid, {}).get(tgt, {}) if tgt else {}

                total_gpa, cnt, fail_cnt, total_mark = 0.0, 0, 0, 0
                row = [i, stu['name'], stu['roll'], stu.get('reg', '')]

                for sub in subs:
                    m = stu_marks.get(sub['code'], {})
                    cq  = min(int(m.get('cq')  or 0), sub['cqMax'])
                    mcq = min(int(m.get('mcq') or 0), sub['mcqMax'])
                    prac = min(int(m.get('prac') or 0), 25) if sub['hasPrac'] else 0
                    theory = cq + mcq
                    tot = theory + prac
                    lg, gp = grade_letter(theory)
                    absent = not m or (m.get('cq', '') == '' and m.get('mcq', '') == '')
                    total_gpa += 0 if absent else gp
                    cnt += 1
                    if not absent and lg == 'F':
                        fail_cnt += 1
                    total_mark += 0 if absent else tot
                    row += ['' if absent else cq, '' if absent else mcq,
                            ('' if absent else prac) if sub['hasPrac'] else '']

                avg = round(total_gpa / cnt, 2) if cnt else 0
                passed = fail_cnt == 0
                row += [total_mark or '', avg if total_mark else '',
                        ('Pass' if passed else 'Fail') if total_mark else '']
                writer.writerow(row)

            writer.writerow([])

    from flask import Response
    output.seek(0)
    bom = '\ufeff'
    return Response(
        bom + output.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename=Results_{group_filter or "All"}_{cls_filter or "AllClasses"}.csv'}
    )


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────
@app.route('/api/health', methods=['GET'])
def health():
    students = _read(STUDENTS_FILE, [])
    marks    = _read(MARKS_FILE, {})
    return jsonify({
        'ok': True,
        'status': 'running',
        'students': len(students),
        'marks_entries': len(marks),
        'timestamp': datetime.utcnow().isoformat() + 'Z',
    })


# ─────────────────────────────────────────────
# Error handlers
# ─────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return jsonify({'ok': False, 'message': str(e)}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({'ok': False, 'message': 'Method not allowed'}), 405

@app.errorhandler(500)
def server_error(e):
    return jsonify({'ok': False, 'message': 'Internal server error'}), 500


# ─────────────────────────────────────────────
# Run
# ─────────────────────────────────────────────
if __name__ == '__main__':
    print("=" * 60)
    print("  HSC Academic Management System — Flask Backend")
    print("  Moinuddin Adarsha Mohila College, Sylhet")
    print("=" * 60)
    print(f"  Data directory : {DATA_DIR}")
    print(f"  Students file  : {STUDENTS_FILE}")
    print(f"  Marks file     : {MARKS_FILE}")
    print()
    print("  Open in browser: http://localhost:5000")
    print("  API Health:      http://localhost:5000/api/health")
    print()
    print("  Available API endpoints:")
    print("    GET  /api/health")
    print("    POST /api/login               { uid, pw }")
    print("    GET  /api/stats")
    print("    GET  /api/students            [?cls=&group=&q=]")
    print("    POST /api/students            { name, roll, cls, group, ... }")
    print("    GET  /api/students/<id>")
    print("    PUT  /api/students/<id>       { ...fields }")
    print("    DEL  /api/students/<id>")
    print("    GET  /api/marks")
    print("    GET  /api/marks/<sid>")
    print("    POST /api/marks/<sid>         { examType, marks: {...} }")
    print("    DEL  /api/marks/<sid>/<exam>")
    print("    GET  /api/settings")
    print("    POST /api/settings            { logo, ... }")
    print("    GET  /api/export/csv          [?cls=&group=&examType=]")
    print("=" * 60)
    print()
    app.run(debug=True, host='0.0.0.0', port=5000)


from flask import Flask, render_template, request, redirect, url_for, send_from_directory, jsonify, abort
import sqlite3, os, time, uuid
from pathlib import Path

app = Flask(__name__)
DB = Path(__file__).resolve().parents[1] / 'results' / 'plates.db'
CHALLAN_DIR = Path(__file__).resolve().parents[1] / 'results' / 'challans'
CHALLAN_DIR.mkdir(parents=True, exist_ok=True)

def query_db(limit=100):
    if not DB.exists():
        return []
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    cur.execute('SELECT id, plate, timestamp, speed, image_path FROM plates ORDER BY id DESC LIMIT ?', (limit,))
    rows = cur.fetchall()
    conn.close()
    return rows

@app.route('/')
def index():
    rows = query_db(100)
    return render_template('dashboard.html', rows=rows)

@app.route('/api/plates', methods=['GET'])
def api_plates():
    rows = query_db(500)
    data = []
    for r in rows:
        data.append({'id': r[0], 'plate': r[1], 'timestamp': r[2], 'speed': r[3], 'image': (r[4].split('/')[-1] if r[4] else None)})
    return jsonify(data)

@app.route('/challan/create', methods=['POST'])
def create_challan():
    # Expected form data: plate, fine_amount (optional), reason (optional)
    plate = request.form.get('plate')
    fine = request.form.get('fine', '0')
    reason = request.form.get('reason', 'Traffic violation')
    if not plate:
        return jsonify({'error': 'plate required'}), 400
    # create a simple challan id and HTML file
    challan_id = str(uuid.uuid4())[:8]
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    challan_html = render_template('challan.html', challan_id=challan_id, plate=plate, fine=fine, reason=reason, timestamp=timestamp)
    path = CHALLAN_DIR / f'challan_{challan_id}.html'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(challan_html)
    return jsonify({'challan_id': challan_id, 'url': f'/challan/{challan_id}'}), 201

@app.route('/challan/<challan_id>')
def view_challan(challan_id):
    path = CHALLAN_DIR / f'challan_{challan_id}.html'
    if not path.exists():
        abort(404)
    return send_from_directory(str(CHALLAN_DIR), path.name)

@app.route('/static-results/<path:filename>')
def static_results(filename):
    return send_from_directory('results/detected_images', filename)

# simple route to stream an output video (served as static file for now)
@app.route('/video/<path:filename>')
def stream_video(filename):
    video_path = Path('results') / filename
    if not video_path.exists():
        abort(404)
    return send_from_directory('results', filename)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')

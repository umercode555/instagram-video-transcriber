from flask import Flask, request, jsonify
from flask_cors import CORS
import yt_dlp, requests, tempfile, os, uuid

app = Flask(__name__)
CORS(app)

@app.route('/transcribe', methods=['POST'])
def transcribe():
    data = request.get_json()
    url = data.get('url', '').strip()
    groq_key = data.get('groq_key', '').strip()
    if not url or not groq_key:
        return jsonify({'error': 'url and groq_key required'}), 400

    workdir = tempfile.mkdtemp()
    out_template = os.path.join(workdir, str(uuid.uuid4()))

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': out_template + '.%(ext)s',
        'quiet': True,
        'noplaylist': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as e:
        return jsonify({'error': f'Download failed: {e}'}), 500

    files = [f for f in os.listdir(workdir)]
    if not files:
        return jsonify({'error': 'No file downloaded'}), 500
    audio_path = os.path.join(workdir, files[0])

    try:
        with open(audio_path, 'rb') as f:
            resp = requests.post(
                'https://api.groq.com/openai/v1/audio/transcriptions',
                headers={'Authorization': f'Bearer {groq_key}'},
                files={'file': (files[0], f)},
                data={'model': 'whisper-large-v3', 'response_format': 'verbose_json'},
                timeout=300,
            )
        resp.raise_for_status()
        result = resp.json()
    except Exception as e:
        return jsonify({'error': f'Transcription failed: {e}'}), 500
    finally:
        try:
            os.remove(audio_path)
        except OSError:
            pass

    return jsonify({
        'text': result.get('text', ''),
        'segments': result.get('segments', []),
    })

if __name__ == '__main__':
    app.run(port=8743, debug=False)

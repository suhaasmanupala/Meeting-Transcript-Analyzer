"""
Flask web application for meeting transcript analyzer.
Provides a web interface for uploading transcripts and downloading analysis results.
"""
import os
import json
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
from agent import MeetingTranscriptAnalyzer

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'output'
app.config['ALLOWED_EXTENSIONS'] = {'txt'}

# Create necessary directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    """Render the main page."""
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze_transcript():
    """Analyze uploaded transcript file(s). Supports single or multiple files."""
    try:
        # Check if files are present
        if 'files' not in request.files:
            # Fallback to single file for backward compatibility
            if 'file' not in request.files:
                return jsonify({'error': 'No file uploaded'}), 400
            files = [request.files['file']]
        else:
            files = request.files.getlist('files')
        
        if not files or all(f.filename == '' for f in files):
            return jsonify({'error': 'No file selected'}), 400
        
        # Filter out empty files
        files = [f for f in files if f.filename != '']
        if not files:
            return jsonify({'error': 'No valid files selected'}), 400
        
        # Validate all files
        for file in files:
            if not allowed_file(file.filename):
                return jsonify({'error': f'Invalid file type: {file.filename}. Please upload .txt files only'}), 400
        
        # Get reference date from form
        reference_date = request.form.get('reference_date', '')
        if not reference_date:
            return jsonify({'error': 'Reference date is required'}), 400
        
        # Validate date format
        try:
            datetime.strptime(reference_date, '%Y-%m-%d')
        except ValueError:
            return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
        
        # Use groq as default provider
        provider = 'groq'
        
        # Initialize analyzer once
        try:
            analyzer = MeetingTranscriptAnalyzer(provider=provider)
        except ImportError as e:
            error_msg = str(e)
            if 'groq' in error_msg.lower():
                return jsonify({'error': 'Groq package not installed. Please run: pip install groq'}), 500
            return jsonify({'error': f'Missing dependency: {error_msg}'}), 500
        except ValueError as e:
            error_msg = str(e)
            if 'API key' in error_msg:
                return jsonify({'error': 'Groq API key is required. Please set GROQ_API_KEY environment variable or create a .env file with your API key.'}), 500
            return jsonify({'error': f'Configuration error: {error_msg}'}), 500
        except Exception as e:
            return jsonify({'error': f'Failed to initialize analyzer: {str(e)}'}), 500
        
        people_dir_path = os.path.join(os.path.dirname(__file__), 'people.json')
        # Check if people.json exists
        if not os.path.exists(people_dir_path):
            return jsonify({'error': f'People directory file not found: {people_dir_path}'}), 500
        
        results = []
        
        # Process each file
        for file in files:
            filepath = None
            filename = None
            transcript = None
            
            try:
                # Save uploaded file
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                
                # Read transcript content with error handling
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        transcript = f.read()
                except UnicodeDecodeError:
                    # Try with different encoding
                    try:
                        with open(filepath, 'r', encoding='latin-1') as f:
                            transcript = f.read()
                    except Exception as e:
                        raise ValueError(f'Failed to read file: {str(e)}')
                
                # Validate transcript has content
                if not transcript:
                    raise ValueError('File is empty or contains no content')
                
                # Remove BOM if present
                if transcript.startswith('\ufeff'):
                    transcript = transcript[1:]
                
                # Ensure transcript is not just whitespace
                if not transcript.strip():
                    raise ValueError('File contains only whitespace. Please upload a file with actual content.')
                
                # Analyze transcript
                try:
                    result = analyzer.analyze(
                        transcript=transcript,
                        people_dir_path=people_dir_path,
                        reference_date=reference_date
                    )
                except ValueError as e:
                    # Clean up uploaded file on error
                    if filepath and os.path.exists(filepath):
                        try:
                            os.remove(filepath)
                        except:
                            pass
                    error_msg = str(e)
                    # Provide more helpful error messages
                    if 'API key' in error_msg or 'GROQ_API_KEY' in error_msg:
                        error_msg = 'API key is missing or invalid. Please set GROQ_API_KEY environment variable.'
                    elif 'JSON' in error_msg or 'parse' in error_msg.lower():
                        error_msg = f'Failed to parse AI response. This may be a temporary issue. Error: {error_msg}'
                    elif 'rate limit' in error_msg.lower() or 'quota' in error_msg.lower():
                        error_msg = 'API rate limit exceeded. Please try again in a few moments.'
                    results.append({
                        'filename': filename,
                        'success': False,
                        'error': f'Analysis failed: {error_msg}',
                        'transcript': transcript  # Still return transcript even on error
                    })
                    continue
                except Exception as e:
                    # Clean up uploaded file on error
                    if filepath and os.path.exists(filepath):
                        try:
                            os.remove(filepath)
                        except:
                            pass
                    error_msg = str(e)
                    # Check for common API errors
                    if '401' in error_msg or 'Unauthorized' in error_msg:
                        error_msg = 'API authentication failed. Please check your API key.'
                    elif '429' in error_msg:
                        error_msg = 'API rate limit exceeded. Please try again later.'
                    elif '500' in error_msg or 'Internal Server Error' in error_msg:
                        error_msg = 'API server error. Please try again in a few moments.'
                    elif 'Connection' in error_msg or 'timeout' in error_msg.lower():
                        error_msg = 'Network connection error. Please check your internet connection and try again.'
                    results.append({
                        'filename': filename,
                        'success': False,
                        'error': f'Analysis failed: {error_msg}',
                        'transcript': transcript  # Still return transcript even on error
                    })
                    continue
                
                # Save result to output file
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                output_filename = f"analysis_{timestamp}_{secure_filename(filename)}.json"
                output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
                
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(result, f, indent=2, ensure_ascii=False)
                
                # Clean up uploaded file
                if filepath and os.path.exists(filepath):
                    try:
                        os.remove(filepath)
                    except:
                        pass
                
                # Add to results
                results.append({
                    'filename': filename,
                    'success': True,
                    'transcript': transcript,  # Include transcript content
                    'result': result,
                    'download_url': f'/api/download/{output_filename}',
                    'output_filename': output_filename
                })
                
            except Exception as e:
                # Clean up uploaded file on error
                if filepath and os.path.exists(filepath):
                    try:
                        os.remove(filepath)
                    except:
                        pass
                # Always include transcript even on error
                error_transcript = transcript if transcript else ''
                if not error_transcript and filepath and os.path.exists(filepath):
                    # Try to read transcript one more time for error display
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            error_transcript = f.read()
                    except:
                        try:
                            with open(filepath, 'r', encoding='latin-1') as f:
                                error_transcript = f.read()
                        except:
                            pass
                
                results.append({
                    'filename': filename or (file.filename if hasattr(file, 'filename') else 'unknown'),
                    'success': False,
                    'error': f'Processing failed: {str(e)}',
                    'transcript': error_transcript
                })
        
        # Return results
        return jsonify({
            'success': True,
            'results': results,
            'total_files': len(results),
            'successful': sum(1 for r in results if r.get('success', False)),
            'failed': sum(1 for r in results if not r.get('success', False))
        })
    
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/api/download/<filename>')
def download_file(filename):
    """Download the analysis result file."""
    try:
        filepath = os.path.join(app.config['OUTPUT_FOLDER'], secure_filename(filename))
        if not os.path.exists(filepath):
            return jsonify({'error': 'File not found'}), 404
        return send_file(filepath, as_attachment=True, download_name=filename)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health')
def health():
    """Health check endpoint."""
    return jsonify({'status': 'ok', 'message': 'Server is running'})

if __name__ == '__main__':
    # Get port from environment variable (for deployment) or default to 5000
    port = int(os.environ.get('PORT', 5000))
    # Disable debug mode in production (set FLASK_ENV=development for debug)
    debug = os.environ.get('FLASK_ENV') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug)

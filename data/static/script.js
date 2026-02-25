// Utility function to escape HTML
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Utility function to format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// DOM Elements - wait for DOM to be ready
let uploadForm, fileInput, fileList, analyzeBtn, loadingSection, resultSection, resultsContainer, errorSection, errorMessage;

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    uploadForm = document.getElementById('uploadForm');
    fileInput = document.getElementById('files');
    fileList = document.getElementById('fileList');
    analyzeBtn = document.getElementById('analyzeBtn');
    loadingSection = document.getElementById('loadingSection');
    resultSection = document.getElementById('resultSection');
    resultsContainer = document.getElementById('resultsContainer');
    errorSection = document.getElementById('errorSection');
    errorMessage = document.getElementById('errorMessage');
    
    // Set today's date as default
    const referenceDateInput = document.getElementById('reference_date');
    if (referenceDateInput) {
        const today = new Date().toISOString().split('T')[0];
        referenceDateInput.value = today;
    }
    
    // Initialize event listeners
    initializeEventListeners();
});

function initializeEventListeners() {
    if (!fileInput || !fileList) return;
    
    // File input change handler
    fileInput.addEventListener('change', (e) => {
        const files = Array.from(e.target.files);
        if (files.length > 0) {
            fileList.innerHTML = files.map((file, index) => `
                <div class="file-item">
                    <span class="file-icon-small">📄</span>
                    <span class="file-name-text">${escapeHtml(file.name)}</span>
                    <span class="file-size">(${formatFileSize(file.size)})</span>
                </div>
            `).join('');
            fileList.classList.add('show');
        } else {
            fileList.innerHTML = '';
            fileList.classList.remove('show');
        }
    });
    
    // Drag and drop functionality
    const fileLabel = document.querySelector('.file-label');
    const fileUploadWrapper = document.querySelector('.file-upload-wrapper');
    
    if (fileUploadWrapper) {
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            fileUploadWrapper.addEventListener(eventName, preventDefaults, false);
        });
        
        ['dragenter', 'dragover'].forEach(eventName => {
            fileUploadWrapper.addEventListener(eventName, highlight, false);
        });
        
        ['dragleave', 'drop'].forEach(eventName => {
            fileUploadWrapper.addEventListener(eventName, unhighlight, false);
        });
        
        fileUploadWrapper.addEventListener('drop', handleDrop, false);
    }
    
    // Form submission
    if (uploadForm) {
        uploadForm.addEventListener('submit', handleFormSubmit);
    }
}

function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
}

function highlight(e) {
    const fileLabel = document.querySelector('.file-label');
    if (fileLabel) {
        fileLabel.style.borderColor = '#4f46e5';
        fileLabel.style.background = 'linear-gradient(135deg, #f3f4f6 0%, #e5e7eb 100%)';
    }
}

function unhighlight(e) {
    const fileLabel = document.querySelector('.file-label');
    if (fileLabel) {
        fileLabel.style.borderColor = '';
        fileLabel.style.background = '';
    }
}

function handleDrop(e) {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (fileInput && files.length > 0) {
        fileInput.files = files;
        // Trigger change event to update file list
        fileInput.dispatchEvent(new Event('change', { bubbles: true }));
    }
}

// Form submission handler
async function handleFormSubmit(e) {
    e.preventDefault();
    
    if (!uploadForm || !fileInput || !analyzeBtn || !loadingSection || !resultSection || !resultsContainer || !errorSection || !errorMessage) {
        console.error('Required DOM elements not found');
        return;
    }
    
    // Hide previous results/errors
    resultSection.style.display = 'none';
    resultsContainer.innerHTML = '';
    errorSection.style.display = 'none';
    
    // Validate files are selected
    if (!fileInput.files || fileInput.files.length === 0) {
        errorMessage.textContent = 'Please select at least one file to upload';
        errorSection.style.display = 'block';
        errorSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
    }
    
    // Validate reference date
    const referenceDateInput = document.getElementById('reference_date');
    if (!referenceDateInput || !referenceDateInput.value) {
        errorMessage.textContent = 'Please select a reference date';
        errorSection.style.display = 'block';
        errorSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
    }
    
    // Show loading
    loadingSection.style.display = 'block';
    analyzeBtn.disabled = true;
    const btnText = analyzeBtn.querySelector('.btn-text');
    const btnLoader = analyzeBtn.querySelector('.btn-loader');
    if (btnText) btnText.style.display = 'none';
    if (btnLoader) btnLoader.style.display = 'inline';
    
    // Create form data
    const formData = new FormData(uploadForm);
    
    try {
        const response = await fetch('/api/analyze', {
            method: 'POST',
            body: formData
        });
        
        let data;
        try {
            data = await response.json();
        } catch (jsonError) {
            throw new Error('Invalid response from server');
        }
        
        // Hide loading
        loadingSection.style.display = 'none';
        analyzeBtn.disabled = false;
        if (btnText) btnText.style.display = 'inline';
        if (btnLoader) btnLoader.style.display = 'none';
        
        if (response.ok && data.success) {
            // Display results for all files
            if (data.results && Array.isArray(data.results)) {
                displayMultipleResults(data.results, data.total_files || data.results.length, data.successful || 0, data.failed || 0);
                resultSection.style.display = 'block';
                
                // Scroll to results
                resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
            } else {
                errorMessage.textContent = 'Invalid response format from server';
                errorSection.style.display = 'block';
                errorSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
        } else {
            // Show error with more details
            let errorText = data.error || 'An error occurred during analysis';
            
            // Provide helpful suggestions based on error type
            if (errorText.includes('API key') || errorText.includes('GROQ_API_KEY')) {
                errorText += '\n\n💡 Tip: Make sure you have set your Groq API key in the .env file or as an environment variable.';
            } else if (errorText.includes('rate limit') || errorText.includes('429')) {
                errorText += '\n\n💡 Tip: Please wait a few moments and try again.';
            } else if (errorText.includes('network') || errorText.includes('connection')) {
                errorText += '\n\n💡 Tip: Check your internet connection and try again.';
            }
            
            errorMessage.innerHTML = errorText.replace(/\n/g, '<br>');
            errorSection.style.display = 'block';
            errorSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    } catch (error) {
        // Hide loading
        loadingSection.style.display = 'none';
        analyzeBtn.disabled = false;
        if (btnText) btnText.style.display = 'inline';
        if (btnLoader) btnLoader.style.display = 'none';
        
        // Show error
        errorMessage.textContent = `Network error: ${error.message}`;
        errorSection.style.display = 'block';
        errorSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
}

// Display results for multiple files
function displayMultipleResults(results, totalFiles, successful, failed) {
    if (totalFiles === 0 || !results || results.length === 0) {
        resultsContainer.innerHTML = '<p>No results to display.</p>';
        return;
    }
    
    let html = `
        <div class="results-summary">
            <h2>✅ Analysis Complete!</h2>
            <p class="summary-stats">
                Processed ${totalFiles} file(s): ${successful} successful, ${failed} failed
            </p>
        </div>
    `;
    
    results.forEach((fileResult, index) => {
        if (fileResult.success) {
            html += createResultCard(fileResult, index);
        } else {
            html += createErrorCard(fileResult, index);
        }
    });
    
    resultsContainer.innerHTML = html;
    
    // Initialize tab switching for all result cards
    initializeTabs();
}

// Create a result card for a single file
function createResultCard(fileResult, index) {
    const result = fileResult.result || {};
    const transcript = fileResult.transcript || '';
    const filename = fileResult.filename || 'Unknown';
    const downloadUrl = fileResult.download_url || '';
    
    return `
        <div class="result-card">
            <div class="result-card-header">
                <h3>📄 ${escapeHtml(filename)}</h3>
                ${downloadUrl ? `
                    <button class="btn-download-small" onclick="window.location.href='${escapeHtml(downloadUrl)}'">
                        📥 Download JSON
                    </button>
                ` : ''}
            </div>
            
            <div class="result-card-tabs">
                <button class="tab-btn active" data-tab="transcript-${index}" data-card="${index}">Transcript</button>
                <button class="tab-btn" data-tab="action-items-${index}" data-card="${index}">Action Items</button>
                <button class="tab-btn" data-tab="decisions-${index}" data-card="${index}">Key Decisions</button>
                <button class="tab-btn" data-tab="risks-${index}" data-card="${index}">Risks & Questions</button>
                <button class="tab-btn" data-tab="emails-${index}" data-card="${index}">Follow-up Emails</button>
                <button class="tab-btn" data-tab="summary-${index}" data-card="${index}">Summary</button>
            </div>
            
            <div class="result-card-content">
                <div id="transcript-${index}" class="tab-pane active">
                    <div class="transcript-display">
                        <pre>${escapeHtml(transcript)}</pre>
                    </div>
                </div>
                <div id="action-items-${index}" class="tab-pane">
                    ${renderActionItems(result.action_items)}
                </div>
                <div id="decisions-${index}" class="tab-pane">
                    ${renderDecisions(result.key_decisions)}
                </div>
                <div id="risks-${index}" class="tab-pane">
                    ${renderRisks(result.risks_questions)}
                </div>
                <div id="emails-${index}" class="tab-pane">
                    ${renderEmails(result.follow_up_emails)}
                </div>
                <div id="summary-${index}" class="tab-pane">
                    ${renderSummary(result.summary)}
                </div>
            </div>
        </div>
    `;
}

// Create an error card for failed files
function createErrorCard(fileResult, index) {
    const transcript = fileResult.transcript || '';
    const filename = fileResult.filename || 'Unknown';
    return `
        <div class="result-card error-card">
            <div class="result-card-header">
                <h3>❌ ${escapeHtml(filename)}</h3>
            </div>
            <div class="error-message">
                <p><strong>Error:</strong> ${escapeHtml(fileResult.error || 'Unknown error')}</p>
                ${transcript ? `
                    <div class="transcript-display">
                        <h4>Uploaded Transcript:</h4>
                        <pre>${escapeHtml(transcript)}</pre>
                    </div>
                ` : ''}
            </div>
        </div>
    `;
}

// Render action items
function renderActionItems(actionItems) {
    if (!actionItems || actionItems.length === 0) {
        return '<p>No action items found.</p>';
    }
    return actionItems.map((item, index) => `
        <div class="action-item">
            <h3>${index + 1}. ${escapeHtml(item.task || 'N/A')}</h3>
            <div class="meta">
                <span class="owner">👤 ${escapeHtml(item.owner || 'Unassigned')}</span>
                ${item.deadline ? `<span class="deadline">📅 ${escapeHtml(item.deadline)}</span>` : ''}
                ${item.priority ? `<span class="priority">⚡ ${escapeHtml(item.priority)}</span>` : ''}
            </div>
            ${item.evidence ? `<div class="evidence">"${escapeHtml(item.evidence)}"</div>` : ''}
        </div>
    `).join('');
}

// Render decisions
function renderDecisions(decisions) {
    if (!decisions || decisions.length === 0) {
        return '<p>No key decisions found.</p>';
    }
    return decisions.map(decision => `
        <div class="decision-item">
            <p>${escapeHtml(decision)}</p>
        </div>
    `).join('');
}

// Render risks
function renderRisks(risks) {
    if (!risks || risks.length === 0) {
        return '<p>No risks or questions identified.</p>';
    }
    return risks.map(risk => `
        <div class="risk-item">
            <p>${escapeHtml(risk)}</p>
        </div>
    `).join('');
}

// Render emails
function renderEmails(emails) {
    if (!emails || emails.length === 0) {
        return '<p>No follow-up emails generated.</p>';
    }
    return emails.map((email, index) => `
        <div class="email-item">
            <h3>Email ${index + 1}</h3>
            <div class="email-header">
                <div class="email-to">To: ${escapeHtml(email.to || 'N/A')}</div>
                <div class="email-subject">Subject: ${escapeHtml(email.subject || 'N/A')}</div>
            </div>
            <div class="email-body">${escapeHtml(email.body || 'N/A')}</div>
        </div>
    `).join('');
}

// Render summary
function renderSummary(summary) {
    if (!summary) {
        return '<p>No summary available.</p>';
    }
    return `<div class="summary-content">${escapeHtml(summary)}</div>`;
}

// Initialize tab switching for result cards
function initializeTabs() {
    // Use event delegation to handle all tab buttons
    if (!document.tabInitialized) {
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('tab-btn')) {
                const btn = e.target;
                const cardIndex = btn.dataset.card;
                const tabName = btn.dataset.tab;
                
                // Get the parent result card
                const resultCard = btn.closest('.result-card');
                if (!resultCard) return;
                
                // Remove active class from all tabs and panes in this card
                resultCard.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                resultCard.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
                
                // Add active class to clicked tab
                btn.classList.add('active');
                
                // Show corresponding pane
                const pane = resultCard.querySelector(`#${tabName}`);
                if (pane) {
                    pane.classList.add('active');
                }
            }
        });
        document.tabInitialized = true;
    }
}
document.addEventListener('DOMContentLoaded', () => {
    const footer = document.querySelector('footer p:last-child');
    if (footer) {
        const year = new Date().getFullYear();
        footer.innerHTML = footer.innerHTML.replace('2026', year);
    }
});

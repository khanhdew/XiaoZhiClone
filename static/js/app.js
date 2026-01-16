/**
 * XiaoZhi Voice Assistant - Admin UI JavaScript
 */

// API Base URL
const API_BASE = '/api/admin';

// State
let providers = [];
let models = [];

// ========================================
// Navigation
// ========================================

document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', (e) => {
        e.preventDefault();
        const section = item.dataset.section;
        showSection(section);
    });
});

function showSection(sectionId) {
    // Update nav
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.toggle('active', item.dataset.section === sectionId);
    });

    // Update sections
    document.querySelectorAll('.section').forEach(section => {
        section.classList.toggle('active', section.id === `section-${sectionId}`);
    });

    // Load data if needed
    if (sectionId === 'providers') {
        loadProviders();
    } else if (sectionId === 'models') {
        loadModels();
    }
}

// ========================================
// API Functions
// ========================================

async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const config = {
        headers: {
            'Content-Type': 'application/json',
        },
        ...options,
    };

    try {
        const response = await fetch(url, config);
        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.detail || `HTTP error ${response.status}`);
        }
        if (response.status === 204) {
            return null;
        }
        return await response.json();
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

// ========================================
// Providers
// ========================================

async function loadProviders() {
    const container = document.getElementById('providers-list');
    container.innerHTML = '<div class="loading"><div class="spinner"></div></div>';

    try {
        providers = await apiRequest('/providers');
        renderProviders();
    } catch (error) {
        showToast('Failed to load providers', 'error');
        container.innerHTML = `
            <div class="empty-state">
                <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/>
                    <line x1="12" x2="12" y1="8" y2="12"/>
                    <line x1="12" x2="12.01" y1="16" y2="16"/>
                </svg>
                <h3>Error loading providers</h3>
                <p>${error.message}</p>
            </div>
        `;
    }
}

function renderProviders() {
    const container = document.getElementById('providers-list');

    if (providers.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect width="20" height="8" x="2" y="2" rx="2" ry="2"/>
                    <rect width="20" height="8" x="2" y="14" rx="2" ry="2"/>
                    <line x1="6" x2="6.01" y1="6" y2="6"/>
                    <line x1="6" x2="6.01" y1="18" y2="18"/>
                </svg>
                <h3>No providers configured</h3>
                <p>Add an LLM provider to get started</p>
            </div>
        `;
        return;
    }

    container.innerHTML = providers.map(provider => `
        <div class="card" data-provider-id="${provider.id}">
            <div class="card-header">
                <div class="card-title">
                    ${provider.name}
                    <span class="badge ${provider.is_active ? 'badge-active' : 'badge-inactive'}">
                        ${provider.is_active ? 'Active' : 'Inactive'}
                    </span>
                </div>
                <div class="card-actions">
                    <button class="btn-icon" onclick="editProvider(${provider.id})" title="Edit">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                        </svg>
                    </button>
                    <button class="btn-icon" onclick="deleteProvider(${provider.id})" title="Delete">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M3 6h18"/>
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>
                            <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
                        </svg>
                    </button>
                </div>
            </div>
            <div class="card-info">
                <div class="card-info-item">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/>
                        <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>
                    </svg>
                    <span style="word-break: break-all;">${provider.base_url}</span>
                </div>
                <div class="card-info-item">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
                    </svg>
                    <span>${provider.models?.length || 0} models</span>
                </div>
            </div>
            <div class="card-footer">
                <button class="btn btn-secondary btn-sm" onclick="fetchModels(${provider.id})">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M21 12a9 9 0 0 1-9 9m9-9a9 9 0 0 0-9-9m9 9H3m9 9a9 9 0 0 1-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0-3-4.03-3-9s1.343-9 3-9"/>
                    </svg>
                    Fetch Models
                </button>
            </div>
        </div>
    `).join('');
}

function showAddProviderModal() {
    document.getElementById('provider-modal-title').textContent = 'Add Provider';
    document.getElementById('provider-form').reset();
    document.getElementById('provider-id').value = '';
    document.getElementById('provider-active').checked = true;
    document.getElementById('connection-result').classList.add('hidden');
    document.getElementById('provider-modal').classList.add('active');
}

function editProvider(id) {
    const provider = providers.find(p => p.id === id);
    if (!provider) return;

    document.getElementById('provider-modal-title').textContent = 'Edit Provider';
    document.getElementById('provider-id').value = provider.id;
    document.getElementById('provider-name').value = provider.name;
    document.getElementById('provider-url').value = provider.base_url;
    document.getElementById('provider-key').value = provider.api_key || '';
    document.getElementById('provider-active').checked = provider.is_active;
    document.getElementById('connection-result').classList.add('hidden');
    document.getElementById('provider-modal').classList.add('active');
}

function closeProviderModal() {
    document.getElementById('provider-modal').classList.remove('active');
}

async function saveProvider(event) {
    event.preventDefault();

    const id = document.getElementById('provider-id').value;
    const data = {
        name: document.getElementById('provider-name').value,
        base_url: document.getElementById('provider-url').value,
        api_key: document.getElementById('provider-key').value || null,
        is_active: document.getElementById('provider-active').checked,
    };

    try {
        if (id) {
            await apiRequest(`/providers/${id}`, {
                method: 'PUT',
                body: JSON.stringify(data),
            });
            showToast('Provider updated', 'success');
        } else {
            await apiRequest('/providers', {
                method: 'POST',
                body: JSON.stringify(data),
            });
            showToast('Provider added', 'success');
        }
        closeProviderModal();
        loadProviders();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function deleteProvider(id) {
    if (!confirm('Are you sure you want to delete this provider?')) {
        return;
    }

    try {
        await apiRequest(`/providers/${id}`, { method: 'DELETE' });
        showToast('Provider deleted', 'success');
        loadProviders();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function testConnection() {
    const resultEl = document.getElementById('connection-result');
    resultEl.textContent = 'Testing connection...';
    resultEl.className = 'connection-result';

    const data = {
        base_url: document.getElementById('provider-url').value,
        api_key: document.getElementById('provider-key').value || null,
    };

    try {
        const result = await apiRequest('/providers/test-connection', {
            method: 'POST',
            body: JSON.stringify(data),
        });

        resultEl.textContent = result.message;
        resultEl.className = `connection-result ${result.success ? 'success' : 'error'}`;
    } catch (error) {
        resultEl.textContent = error.message;
        resultEl.className = 'connection-result error';
    }
}

async function fetchModels(providerId) {
    try {
        const models = await apiRequest(`/providers/${providerId}/fetch-models`, {
            method: 'POST',
        });
        showToast(`Fetched ${models.length} models`, 'success');
        loadProviders();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ========================================
// Models
// ========================================

async function loadModels() {
    const container = document.getElementById('models-list');
    container.innerHTML = '<tr><td colspan="4" class="loading"><div class="spinner"></div></td></tr>';

    try {
        // Load providers first to get names
        providers = await apiRequest('/providers');
        models = await apiRequest('/models');
        renderModels();
    } catch (error) {
        showToast('Failed to load models', 'error');
        container.innerHTML = `<tr><td colspan="4">Error: ${error.message}</td></tr>`;
    }
}

function renderModels() {
    const container = document.getElementById('models-list');

    if (models.length === 0) {
        container.innerHTML = `
            <tr>
                <td colspan="4" class="empty-state">
                    No models available. Add a provider and fetch models first.
                </td>
            </tr>
        `;
        return;
    }

    container.innerHTML = models.map(model => {
        const provider = providers.find(p => p.id === model.provider_id);
        return `
            <tr>
                <td class="model-id">${model.model_id}</td>
                <td>${provider?.name || 'Unknown'}</td>
                <td>
                    ${model.is_default ? '<span class="default-badge">Default</span>' : 
                      `<button class="btn btn-secondary btn-sm" onclick="setDefaultModel(${model.id})">Set Default</button>`}
                </td>
                <td>
                    <button class="btn-icon" onclick="deleteModel(${model.id})" title="Delete">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M3 6h18"/>
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>
                            <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
                        </svg>
                    </button>
                </td>
            </tr>
        `;
    }).join('');
}

async function setDefaultModel(modelId) {
    try {
        await apiRequest('/models/set-default', {
            method: 'POST',
            body: JSON.stringify({ model_id: modelId }),
        });
        showToast('Default model updated', 'success');
        loadModels();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

async function deleteModel(modelId) {
    if (!confirm('Are you sure you want to delete this model?')) {
        return;
    }

    try {
        await apiRequest(`/models/${modelId}`, { method: 'DELETE' });
        showToast('Model deleted', 'success');
        loadModels();
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ========================================
// Settings
// ========================================

async function saveSettings() {
    const settings = {
        asr_model_size: document.getElementById('setting-asr-model').value,
        language: document.getElementById('setting-language').value,
        tts_device: document.getElementById('setting-tts-device').value,
    };

    try {
        for (const [key, value] of Object.entries(settings)) {
            await apiRequest(`/settings/${key}`, {
                method: 'PUT',
                body: JSON.stringify({ value }),
            });
        }
        showToast('Settings saved', 'success');
    } catch (error) {
        showToast(error.message, 'error');
    }
}

// ========================================
// Toast Notifications
// ========================================

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            ${type === 'success' ? '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="M22 4 12 14.01l-3-3"/>' :
              type === 'error' ? '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>' :
              '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="16" y2="12"/><line x1="12" x2="12.01" y1="8" y2="8"/>'}
        </svg>
        <span>${message}</span>
    `;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ========================================
// Initialize
// ========================================

document.addEventListener('DOMContentLoaded', () => {
    loadProviders();
});

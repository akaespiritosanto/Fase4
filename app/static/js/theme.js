/**
 * ILHA FROTA - Theme Management
 * Handles light/dark mode switching and persistence
 */

class ThemeManager {
    constructor() {
        this.currentTheme = this.getStoredTheme() || this.getSystemTheme();
        this.init();
    }

    init() {
        // Apply initial theme
        this.applyTheme(this.currentTheme);
        
        // Set up theme toggle button
        this.setupThemeToggle();
        
        // Listen for system theme changes
        this.setupSystemThemeListener();
        
        // Update time display
        this.updateTime();
        setInterval(() => this.updateTime(), 1000);
    }

    getSystemTheme() {
        return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }

    getStoredTheme() {
        return localStorage.getItem('ilha-frota-theme');
    }

    storeTheme(theme) {
        localStorage.setItem('ilha-frota-theme', theme);
    }

    applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        this.currentTheme = theme;
        this.storeTheme(theme);
        this.updateThemeToggleIcon();
    }

    toggleTheme() {
        const newTheme = this.currentTheme === 'light' ? 'dark' : 'light';
        this.applyTheme(newTheme);
    }

    setupThemeToggle() {
        const toggleButton = document.getElementById('theme-toggle');
        if (toggleButton) {
            toggleButton.addEventListener('click', () => this.toggleTheme());
        }
    }

    updateThemeToggleIcon() {
        const toggleButton = document.getElementById('theme-toggle');
        if (toggleButton) {
            toggleButton.innerHTML = this.currentTheme === 'light' ? '🌙' : '☀️';
            toggleButton.setAttribute('aria-label', 
                this.currentTheme === 'light' ? 'Ativar modo escuro' : 'Ativar modo claro'
            );
        }
    }

    setupSystemThemeListener() {
        window.matchMedia('(prefers-color-scheme: dark)')
            .addEventListener('change', (e) => {
                // Only auto-switch if user hasn't manually set a preference
                if (!this.getStoredTheme()) {
                    this.applyTheme(e.matches ? 'dark' : 'light');
                }
            });
    }

    updateTime() {
        const timeElements = document.querySelectorAll('.current-time');
        const now = new Date();
        
        const timeString = now.toLocaleTimeString('pt-BR', {
            hour: '2-digit',
            minute: '2-digit'
        });
        
        const dateString = now.toLocaleDateString('pt-BR', {
            day: '2-digit',
            month: 'short',
            year: 'numeric'
        });
        
        const fullTimeString = `${timeString} - ${dateString}`;
        
        timeElements.forEach(element => {
            element.textContent = fullTimeString;
        });
    }

    // Utility method to get current theme for other scripts
    getCurrentTheme() {
        return this.currentTheme;
    }
}

// Form interaction handlers
class FormManager {
    constructor() {
        this.init();
    }

    init() {
        this.setupOptionButtons();
        this.setupCustomInputToggle();
        this.setupFormValidation();
    }

    setupOptionButtons() {
        const optionButtons = document.querySelectorAll('.option-btn');
        optionButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                // Remove selected class from all buttons
                optionButtons.forEach(btn => btn.classList.remove('selected'));
                
                // Add selected class to clicked button
                e.target.classList.add('selected');
                
                // Update hidden input if exists
                const hiddenInput = document.querySelector('input[name="reason"], input[name="emergency_type"]');
                if (hiddenInput) {
                    hiddenInput.value = e.target.dataset.value;
                }
                
                // Show/hide custom input based on selection
                this.toggleCustomInput(e.target.dataset.value === 'outro');
                
                // Enable submit button
                this.enableSubmitButton();
            });
        });
    }

    setupCustomInputToggle() {
        const customInput = document.getElementById('custom_reason');
        if (customInput) {
            customInput.addEventListener('input', () => {
                this.enableSubmitButton();
            });
        }
    }

    toggleCustomInput(show) {
        const customSection = document.querySelector('.custom-input-section');
        if (customSection) {
            customSection.style.display = show ? 'block' : 'none';
            
            const customInput = document.getElementById('custom_reason');
            if (customInput) {
                if (show) {
                    customInput.focus();
                } else {
                    customInput.value = '';
                }
            }
        }
    }

    enableSubmitButton() {
        const submitButtons = document.querySelectorAll('.alert-btn, .btn[type="submit"]');
        const selectedOption = document.querySelector('.option-btn.selected');
        const customInput = document.getElementById('custom_reason');
        
        let shouldEnable = false;
        
        if (selectedOption) {
            if (selectedOption.dataset.value === 'outro') {
                shouldEnable = customInput && customInput.value.trim().length > 0;
            } else {
                shouldEnable = true;
            }
        }
        
        submitButtons.forEach(button => {
            button.disabled = !shouldEnable;
            button.style.opacity = shouldEnable ? '1' : '0.5';
        });
    }

    setupFormValidation() {
        const forms = document.querySelectorAll('form');
        forms.forEach(form => {
            form.addEventListener('submit', (e) => {
                if (!this.validateForm(form)) {
                    e.preventDefault();
                    this.showValidationError('Por favor, preencha todos os campos obrigatórios.');
                }
            });
        });
    }

    validateForm(form) {
        const requiredInputs = form.querySelectorAll('input[required], textarea[required]');
        let isValid = true;
        
        requiredInputs.forEach(input => {
            if (!input.value.trim()) {
                isValid = false;
                input.classList.add('error');
            } else {
                input.classList.remove('error');
            }
        });
        
        return isValid;
    }

    showValidationError(message) {
        // Create or update error message
        let errorDiv = document.querySelector('.validation-error');
        if (!errorDiv) {
            errorDiv = document.createElement('div');
            errorDiv.className = 'flash-message flash-error validation-error';
            const flashContainer = document.querySelector('.flash-messages') || 
                                 document.querySelector('.main-content');
            flashContainer.insertBefore(errorDiv, flashContainer.firstChild);
        }
        
        errorDiv.textContent = message;
        
        // Auto-hide after 5 seconds
        setTimeout(() => {
            if (errorDiv.parentNode) {
                errorDiv.parentNode.removeChild(errorDiv);
            }
        }, 5000);
    }
}

// Bluetooth status simulation (for demo purposes)
class StatusManager {
    constructor() {
        this.bluetoothConnected = true;
        this.init();
    }

    init() {
        this.updateBluetoothStatus();
        // Simulate occasional bluetooth disconnection for realism
        setInterval(() => {
            if (Math.random() < 0.05) { // 5% chance every interval
                this.bluetoothConnected = !this.bluetoothConnected;
                this.updateBluetoothStatus();
            }
        }, 10000); // Check every 10 seconds
    }

    updateBluetoothStatus() {
        const statusElements = document.querySelectorAll('.bluetooth-status');
        const statusText = this.bluetoothConnected ? 'ligado' : 'desconectado';
        
        statusElements.forEach(element => {
            element.textContent = `Bluetooth: ${statusText}`;
            element.style.color = this.bluetoothConnected ? 'inherit' : '#e74c3c';
        });
    }
}

// Initialize everything when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    // Initialize theme management
    window.themeManager = new ThemeManager();
    
    // Initialize form management
    window.formManager = new FormManager();
    
    // Initialize status management
    window.statusManager = new StatusManager();
    
    // Add smooth transitions after page load
    setTimeout(() => {
        document.body.style.transition = 'background-color 0.3s ease, color 0.3s ease';
    }, 100);
});

// Handle page visibility changes to update time when page becomes visible
document.addEventListener('visibilitychange', () => {
    if (!document.hidden && window.themeManager) {
        window.themeManager.updateTime();
    }
});

// Export for use in other scripts if needed
window.IlhaFrota = {
    ThemeManager,
    FormManager,
    StatusManager
};
import { initAccessibility } from './accessibility.js';
import { initCameraExperience } from './spatial-experience.js';

document.addEventListener('DOMContentLoaded', () => {
    initAccessibility();
    initCameraExperience();
});

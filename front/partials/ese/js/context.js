// Contexto compartido: raíz, estado, elementos fijos y acciones de navegación.
//
// Las vistas llaman `ctx.actions.*` (abrir programa, abrir estudiante) sin
// importar el controlador; así no hay dependencias circulares entre módulos.

import { filterElements } from '../../shared/js/filters-panel.js';
import { createState } from './state.js';

export function createContext(root) {
    const filterPanel = filterElements(root);
    return {
        root: root,
        state: createState(root),
        filterPanel: filterPanel,
        summary: root.querySelector('[data-summary="ese"]'),
        programCards: root.querySelector('[data-program-cards]'),
        elements: {
            content: root.querySelector('[data-dashboard-content]'),
            loading: root.querySelector('[data-dashboard-loading]'),
            errorBox: root.querySelector('[data-dashboard-error]'),
            noImport: root.querySelector('[data-dashboard-no-import]'),
            yearFilter: filterPanel.year,
            subjectFilter: filterPanel.subject,
            periodFilter: filterPanel.period,
            momentFilter: filterPanel.moment,
            studentSearch: root.querySelector('[data-student-search]')
        },
        // Las asigna el controlador.
        actions: {
            openProgram: null,
            openStudent: null
        }
    };
}

// Crear cuenta: datos, rol y alcance (facultades o programas). Solo superadmin.

import { adminChange, adminList, setStatus } from '../../shared/js/admin.js';
import { accountScope, programsFrom, scopeProblem } from '../../shared/js/account-scope.js';

const root = document.querySelector('[data-create-user]');

if (root) {
    const csrfToken = root.dataset.csrfToken;
    const form = root.querySelector('[data-form]');
    const status = root.querySelector('[data-status]');
    const submit = form.querySelector('button[type=submit]');
    let scope = null;

    Promise.all([adminList('roles'), adminList('faculties'), adminList('programs')])
        .then(([roles, faculties, catalog]) => {
            scope = accountScope({ roles: roles, faculties: faculties, programs: programsFrom(catalog) }, {});
            root.querySelector('[data-role-slot]').replaceWith(scope.roleField);
            root.querySelector('[data-scope-slot]').replaceChildren(scope.scopeNode);
            submit.disabled = false;
        })
        .catch((error) => setStatus(status, 'No fue posible cargar los roles: ' + error.message, true));

    form.addEventListener('submit', (event) => {
        event.preventDefault();
        if (!scope || !form.reportValidity()) {
            return;
        }
        const value = scope.value();
        const problem = scopeProblem(value);
        if (problem) {
            setStatus(status, problem, true);
            status.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return;
        }
        const data = Object.assign({
            full_name: form.elements.full_name.value.trim(),
            username: form.elements.username.value.trim(),
            email: form.elements.email.value.trim(),
            password: form.elements.password.value
        }, value);

        submit.disabled = true;
        setStatus(status, '', false);
        adminChange(csrfToken, 'users', 'create', null, data)
            .then((user) => {
                form.reset();
                // reset() también deja el rol en el primero; el alcance se limpia solo.
                form.elements.role.dispatchEvent(new Event('change'));
                setStatus(status, 'Se creó la cuenta de ' + user.full_name + ' (' + (user.role_name || user.role) + ').', false);
                window.scrollTo({ top: 0, behavior: 'smooth' });
            })
            .catch((error) => {
                setStatus(status, error.message, true);
                status.scrollIntoView({ behavior: 'smooth', block: 'center' });
            })
            .finally(() => {
                submit.disabled = false;
            });
    });
}

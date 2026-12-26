// Home page: choose a person in the simulated school and see only what they see.
(function () {
    const plan = document.getElementById('school-plan');
    if (!plan) return;

    const people = plan.querySelector('.plan__people');
    const buttons = Array.from(people.querySelectorAll('button'));
    const sheet = plan.querySelector('.plan__sheet');
    const seen = plan.querySelector('.plan__seen');
    const dots = Array.from(plan.querySelectorAll('.plan__dot'));
    const who = plan.querySelector('.plan__who strong');
    const doing = plan.querySelector('.plan__who span');
    const quote = plan.querySelector('.plan__quote');
    const everyone = { where: who.textContent, doing: doing.textContent };

    // Center the plan on a point without showing anything past its edges.
    function shift(center, zoom) {
        return Math.min(0, Math.max(100 - 100 * zoom, 50 - center * zoom));
    }

    function show(index) {
        const data = buttons[index].dataset;
        const zoom = Number(data.zoom) || 1;

        buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
        sheet.style.setProperty('--zoom', zoom);
        sheet.style.setProperty('--dot', 0.6 * Math.sqrt(zoom));
        sheet.style.transform = `translate(${shift(Number(data.x) || 50, zoom)}%, ${shift(Number(data.y) || 50, zoom)}%) scale(${zoom})`;
        seen.style.clipPath = data.sees || 'none';
        dots.forEach((dot, i) => {
            dot.style.opacity = index === 0 || index === i + 1 ? 1 : 0;
        });

        who.textContent = data.where || everyone.where;
        doing.textContent = data.doing || everyone.doing;
        quote.textContent = data.quote || '';
    }

    buttons.forEach((button, i) => button.addEventListener('click', () => show(i)));
    people.hidden = false;
})();

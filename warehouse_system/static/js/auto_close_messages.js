document.querySelectorAll('.global-message').forEach(msg => {
    // auto closing the message after 5s
    setTimeout(() => {
        msg.classList.add('closing');
    }, 5000);

    msg.addEventListener('animationend', e => {
        if (msg.classList.contains('closing')) {
            msg.remove();
        }
    });
});

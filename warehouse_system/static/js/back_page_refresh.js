document.getElementById("back-btn").addEventListener("click", () => {
    if (document.referrer) {
        window.location.replace(document.referrer);
    } else {
        window.location.href = "{% url 'main_dashboard' %}";
    }
});
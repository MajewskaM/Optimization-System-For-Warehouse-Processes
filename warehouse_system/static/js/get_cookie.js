// function used to communicate with Django, system backend
export function getCookie(name) {
    const match = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    // return cookie or null
    return match ? match.pop() : null;
}
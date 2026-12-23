document.addEventListener("DOMContentLoaded", () => {

    const iconoOjo = `
        <svg xmlns="http://www.w3.org/2000/svg"
            width="20" height="20" viewBox="0 0 24 24"
            fill="none" stroke="currentColor"
            stroke-width="2" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7"/>
            <circle cx="12" cy="12" r="3"/>
        </svg>
    `;

    const iconoOjoCerrado = `
        <svg xmlns="http://www.w3.org/2000/svg"
            width="20" height="20" viewBox="0 0 24 24"
            fill="none" stroke="currentColor"
            stroke-width="2" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <path d="M3 3l18 18"/>
            <path d="M10.6 10.7a2 2 0 0 0 2.7 2.7"/>
            <path d="M9.9 5.2A11 11 0 0 1 12 5c6.5 0 10 7 10 7a15 15 0 0 1-3 3.8"/>
            <path d="M6.3 6.3A17 17 0 0 0 2 12s3.5 7 10 7a11 11 0 0 0 5.7-1.7"/>
        </svg>
    `;

    function agregarDescripcion(campo, id) {

        const actual = campo.getAttribute("aria-describedby") || "";

        campo.setAttribute(
            "aria-describedby",
            `${actual} ${id}`.trim()
        );
    }

    // Mostrar y ocultar contraseñas

    const campos = document.querySelectorAll(
        '.formulario-cuenta input[type="password"]'
    );

    campos.forEach(campo => {

        const contenedor = document.createElement("div");
        contenedor.className = "campo-contrasena";

        campo.parentNode.insertBefore(contenedor, campo);
        contenedor.appendChild(campo);

        const boton = document.createElement("button");

        boton.type = "button";
        boton.className = "boton-ver-contrasena";
        boton.innerHTML = iconoOjo;
        boton.setAttribute("aria-label", "Mostrar contraseña");

        boton.addEventListener("click", () => {

            const oculta = campo.type === "password";

            campo.type = oculta ? "text" : "password";

            boton.innerHTML = oculta
                ? iconoOjoCerrado
                : iconoOjo;

            boton.setAttribute(
                "aria-label",
                oculta
                    ? "Ocultar contraseña"
                    : "Mostrar contraseña"
            );
        });

        contenedor.appendChild(boton);
    });

    // Requisitos dinámicos y confirmación

    document.querySelectorAll(".formulario-cuenta").forEach(form => {

        const clave = form.querySelector(
            '[name="password1"], [name="new_password1"]'
        );

        const confirmacion = form.querySelector(
            '[name="password2"], [name="new_password2"]'
        );

        if (!clave) return;

        let haEscrito = false;

        const reglas = [
            {
                texto: "Entre 8 y 128 caracteres",
                comprobar: valor =>
                    Array.from(valor).length >= 8 &&
                    Array.from(valor).length <= 128
            },
            {
                texto: "Al menos una letra mayúscula",
                comprobar: valor => /\p{Uppercase}/u.test(valor)
            },
            {
                texto: "Al menos una letra minúscula",
                comprobar: valor => /\p{Lowercase}/u.test(valor)
            },
            {
                texto: "Al menos un número",
                comprobar: valor => /\p{Nd}/u.test(valor)
            },
            {
                texto: "Al menos un carácter especial",
                comprobar: valor => /[\p{P}\p{S}]/u.test(valor)
            }
        ];

        const lista = document.createElement("ul");

        lista.className = "requisitos-clave";
        lista.id = `${clave.id}-requisitos`;
        lista.hidden = true;

        const elementos = reglas.map(regla => {

            const elemento = document.createElement("li");

            elemento.textContent = regla.texto;

            lista.appendChild(elemento);

            return elemento;
        });

        clave.closest(".campo-contrasena").after(lista);

        agregarDescripcion(clave, lista.id);

        function actualizarRequisitos() {

            const valor = clave.value;
            const enfocado = document.activeElement === clave;

            let todosCumplidos = true;

            reglas.forEach((regla, indice) => {

                const cumple = regla.comprobar(valor);
                const elemento = elementos[indice];

                elemento.classList.toggle("cumplido", cumple);
                elemento.classList.toggle("pendiente", !cumple);

                // Fuera del campo solo aparecen los requisitos faltantes.
                elemento.hidden = !enfocado && cumple;

                if (!cumple) {
                    todosCumplidos = false;
                }
            });

            lista.hidden =
                todosCumplidos ||
                (!enfocado && !haEscrito);
        }

        clave.addEventListener("focus", actualizarRequisitos);

        clave.addEventListener("input", () => {

            haEscrito = true;
            actualizarRequisitos();
        });

        clave.addEventListener("blur", actualizarRequisitos);

        // Comprobar coincidencia de contraseñas

        if (confirmacion) {

            const mensaje = document.createElement("div");

            mensaje.className = "mensaje-confirmacion";
            mensaje.id = `${confirmacion.id}-coincidencia`;
            mensaje.hidden = true;

            mensaje.setAttribute("aria-live", "polite");

            confirmacion.closest(".campo-contrasena").after(mensaje);

            agregarDescripcion(confirmacion, mensaje.id);

            function comprobarCoincidencia() {

                if (confirmacion.value.length === 0) {
                    mensaje.hidden = true;
                    return;
                }

                const coincide = clave.value === confirmacion.value;

                mensaje.hidden = false;

                mensaje.textContent = coincide
                    ? "Las contraseñas coinciden."
                    : "Las contraseñas no coinciden.";

                mensaje.classList.toggle("cumplido", coincide);
                mensaje.classList.toggle("pendiente", !coincide);
            }

            confirmacion.addEventListener(
                "input",
                comprobarCoincidencia
            );

            clave.addEventListener(
                "input",
                comprobarCoincidencia
            );
        }
    });
});

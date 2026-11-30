# SpanishWorld PZ Launcher · Variante B

La variante B usa un menú lateral fijo con Inicio, Cuenta, Reparar y Soporte. El contenido cambia a la derecha. La barra superior contiene el selector ES/EN y los controles de ventana. El área útil se diseña para 1100 × 700 sin desplazamiento general. Los registros y las listas extensas tendrán desplazamiento propio.

## Dirección visual de la referencia

El inicio coloca «Tu equipo» a la izquierda, el logotipo oficial y el botón principal en el centro y el formulario «Cuenta» a la derecha. El acceso Cuenta del menú abre ese mismo formulario en una vista dedicada. Reparar y Soporte permanecen accesibles desde el menú y como acciones secundarias bajo el botón principal. Opciones avanzadas ocupa la franja inferior y empieza plegada.

La referencia guía los marcos biselados, los bordes luminosos y el degradado cian a violeta de la acción principal. La ambientación se compone con un horizonte, una rejilla en perspectiva y lluvia de caracteres tenue. El contenido de las tarjetas mantiene un fondo oscuro para que los campos y los estados se lean a 1100 × 700. El estado del juego y el verbo del botón se mantienen coherentes: «Instalar» cuando falta preparación y «Jugar» cuando está listo.

La referencia adicional de «Jugar» define un botón ancho con esquinas recortadas, borde violeta luminoso, triángulo claro y texto grueso en cursiva. El estilo reutilizable está en `variante_b/assets/controles.css`. Se aplica sobre un botón HTML con texto traducible e icono decorativo.

## Recorrido

- Primera apertura: bienvenida y selección de idioma. Inicio muestra el equipo, el estado del juego y de ZombieBuddy y un botón Instalar o Jugar. La RAM y la ruta se agrupan en Opciones avanzadas, plegadas por defecto.
- Instalación: seis pasos con estados visibles, progreso global, carrusel de imágenes de carga y registro plegable. El paso de colección abre la guía con dos ilustraciones originales, el contador de descargas, la lista de mods que faltan y el botón Ya me he suscrito. Al descargar todos los mods, la instalación continúa.
- Todo listo: botón Jugar y recordatorio de volver a abrir el launcher tras verificar los archivos en Steam.
- Cuenta: usuario, contraseña, mostrar u ocultar y Recordar. La demostración no guarda contraseñas de forma persistente.
- Reparar: escaneo y resumen seguido de un informe con estados OK, Arreglado y Error. Soporte muestra la carpeta y los archivos recabados y permite abrirla.
- Los fallos de la API se muestran en la pantalla correspondiente con una acción de reintento cuando procede.

## Recursos y demostración

HTML, CSS y JavaScript sin dependencias de red. La paleta y el logo serán los de Spanish World. La lluvia de caracteres, la rejilla y el pulso del logo respetarán la preferencia de movimiento reducido. Las imágenes de carga se reservan para el carrusel.

Los textos se mantienen en JSON ES/EN. La demostración por doble clic usa una copia generada de esos catálogos como script local para evitar restricciones de lectura de JSON desde `file://`. El adaptador usa el puente de pywebview cuando está disponible y el mock asíncrono en el navegador. Los controles nativos de ventana y el selector de carpeta dependen del puente para actuar sobre Windows.

La entrega incluirá `variante_b/index.html`, estilos, lógica, mock, catálogos y README. Las dos ilustraciones y las capturas PNG de las pantallas estarán en `assets/`. Se verificará el flujo offline completo a 1100 × 700, el cambio de idioma y la ausencia de desplazamiento general.

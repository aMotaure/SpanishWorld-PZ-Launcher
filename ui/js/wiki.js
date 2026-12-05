/* Contenido de la Wiki del launcher. Formato: array de bloques {type, text} o {type, items}. */
'use strict';
window.WIKI = {
  es: {
    intro: [
      { type: 'h2', text: 'Bienvenido a Spanish World' },
      { type: 'p', text: 'Spanish World es un servidor de Project Zomboid en español con una colección curada de mods, eventos especiales y una comunidad activa. Llevamos varias temporadas online y seguimos creciendo.' },
      { type: 'h3', text: 'Primeros pasos' },
      { type: 'list', items: [
        'Instala los mods desde la pestaña Instalación. El launcher se encarga de todo.',
        'Entra al servidor pulsando JUGAR. Se conectará automáticamente.',
        'Si tienes problemas, usa la pestaña Reparar o contacta con el soporte.',
        'Configura tu cuenta en la pestaña Perfil para acceder a todas las funciones.'
      ] },
      { type: 'h3', text: 'El launcher' },
      { type: 'p', text: 'Este launcher se actualiza solo. Cuando haya una nueva versión aparecerá un aviso y podrás actualizar con un clic. También gestiona la compresión de texturas y la memoria RAM del juego.' },
      { type: 'h3', text: 'Comunidad' },
      { type: 'list', items: [
        'Clasificación — Compara tus estadísticas con otros supervivientes.',
        'Mi ficha — Ve tu personaje en 3D con todo su equipo.',
        'Sugerencias — Propón mods nuevos y vota los de otros.',
        'Mapa — Explora el mundo del servidor con todas las ubicaciones.'
      ] },
      { type: 'h3', text: 'Eventos' },
      { type: 'p', text: 'Organizamos eventos regularmente: hordas especiales, carreras de vehículos, torneos PvP y más. Consulta Discord para las fechas y los detalles.' }
    ],
    mods: [
      { type: 'h2', text: 'Mods de Spanish World' },
      { type: 'p', text: 'El servidor usa una colección curada de mods organizados en packs temáticos. Todos se instalan automáticamente desde la pestaña Instalación.' },
      { type: 'h3', text: 'Packs principales' },
      { type: 'list', items: [
        'Núcleo — Mods esenciales del servidor: memoria, rendimiento, perfil y sistemas base.',
        'Vehículos — Coches, motos, camiones y mejoras de conducción.',
        'EFZ — Expansión Final Zombie: eventos progresivos y misiones.',
        'Armas y Amenazas — Armas de fuego, cuerpo a cuerpo, bandidos y zombis especiales.',
        'Jugabilidad — Sistemas nuevos: crafting, profesiones, habilidades y oficios B42.',
        'Coleccionables — Tazos de máquina expendedora, cromos y objetos únicos.',
        'Apariencia — Ropa, peinados, tatuajes y personalización visual.',
        'Mundo A — Mapas adicionales: Raven Creek, Greenleaf, Savannah y más.'
      ] },
      { type: 'link', text: 'Ver lista completa de mods en Steam', url: 'https://steamcommunity.com/sharedfiles/filedetails/?id=3834764202' },
      { type: 'h3', text: 'Mods Java' },
      { type: 'p', text: 'Algunos mods usan código Java (archivos .jar). La primera vez que entres, el juego te pedirá permiso para ejecutarlos. Solo acepta los que aparezcan verificados por Spanish World.' }
    ],
    faq: [
      { type: 'h2', text: 'Preguntas frecuentes' },
      { type: 'h3', text: '¿Cómo me conecto al servidor?' },
      { type: 'p', text: 'Pulsa el botón JUGAR en la pantalla de inicio. El launcher se encarga de conectarte automáticamente. Necesitas tener una cuenta configurada en la pestaña Perfil.' },
      { type: 'h3', text: '¿Qué hago si se me cierra el juego?' },
      { type: 'p', text: 'Ve a la pestaña Soporte y genera un zip de soporte. Envíalo por Discord al equipo de administración. También puedes usar la pestaña Reparar para solucionar problemas comunes.' },
      { type: 'h3', text: '¿Puedo sugerir un mod?' },
      { type: 'p', text: 'Sí, en la pestaña Comunidad > Sugerencias puedes proponer mods nuevos. Pega el enlace del Workshop y la comunidad votará.' },
      { type: 'h3', text: '¿Cuándo se reinicia el servidor?' },
      { type: 'p', text: 'Cada 6 horas: a las 00:00, 06:00, 12:00 y 18:00. Se avisa 15 y 5 minutos antes. El launcher te avisará si está cerca un reinicio.' },
      { type: 'h3', text: '«El servidor tiene otra versión de los mods»' },
      { type: 'p', text: 'Hay una actualización en curso. Espera al reinicio que indica el launcher y vuelve a pulsar JUGAR. Los mods se actualizarán solos.' },
      { type: 'h3', text: '¿Puedo jugar PvP?' },
      { type: 'p', text: 'El PvP solo está permitido en las zonas marcadas o mediante acuerdo entre ambas partes. Fuera de esas zonas, el PvP no está activado.' },
      { type: 'h3', text: 'Olvidé mi contraseña' },
      { type: 'p', text: 'Pide en Discord que te la cambien. Nunca la escribas en un canal público.' },
      { type: 'h3', text: '¿Cómo funciona la compresión de texturas?' },
      { type: 'p', text: 'En la pestaña Perfil > Texturas puedes activarla. Reduce el uso de memoria a costa de algo de nitidez. Recomendada si tienes menos de 32 GB de RAM.' }
    ]
  },
  en: {
    intro: [
      { type: 'h2', text: 'Welcome to Spanish World' },
      { type: 'p', text: 'Spanish World is a Spanish-speaking Project Zomboid server with a curated mod collection, special events, and an active community.' },
      { type: 'h3', text: 'Getting started' },
      { type: 'list', items: [
        'Install the mods from the Install tab. The launcher handles everything.',
        'Join the server by clicking PLAY. It will connect automatically.',
        'If you have issues, use the Repair tab or contact support.',
        'Set up your account in the Profile tab to access all features.'
      ] },
      { type: 'h3', text: 'The launcher' },
      { type: 'p', text: 'This launcher updates itself. When a new version is available you will see a banner and can update with one click.' }
    ],
    mods: [
      { type: 'h2', text: 'Spanish World Mods' },
      { type: 'p', text: 'The server uses a curated collection of mods organized in thematic packs.' },
      { type: 'h3', text: 'Main packs' },
      { type: 'list', items: [
        'Core — Essential server mods: memory, performance and base systems.',
        'Vehicles — Cars, bikes, trucks and driving improvements.',
        'EFZ — Final Zombie Expansion: progressive events and missions.',
        'Weapons & Threats — Firearms, melee weapons, bandits and special zombies.',
        'Gameplay — New systems: crafting, professions, skills and B42 trades.',
        'Collectibles — Vending machine cards and unique collectible items.',
        'Appearance — Clothing, hairstyles, tattoos and visual customization.',
        'World A — Additional maps: Raven Creek, Greenleaf, Savannah and more.'
      ] }
    ],
    faq: [
      { type: 'h2', text: 'Frequently Asked Questions' },
      { type: 'h3', text: 'How do I connect to the server?' },
      { type: 'p', text: 'Press the PLAY button on the home screen. The launcher connects you automatically.' },
      { type: 'h3', text: 'What if the game crashes?' },
      { type: 'p', text: 'Go to the Support tab and generate a support zip. Send it to the admin team on Discord.' },
      { type: 'h3', text: 'Can I suggest a mod?' },
      { type: 'p', text: 'Yes, in the Community > Suggestions tab you can propose new mods. Paste the Workshop link and the community will vote.' },
      { type: 'h3', text: 'When does the server restart?' },
      { type: 'p', text: 'Every 6 hours: at 00:00, 06:00, 12:00 and 18:00. Warnings are sent 15 and 5 minutes before.' }
    ]
  }
};

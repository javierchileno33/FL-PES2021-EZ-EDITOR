"""Localized tooltips for all 25 player abilities, 48 player skills, and position ratings (ES/EN)."""

ABILITY_TIPS_ES = (
    "Qué tan rápido reacciona el jugador al atacar, busca espacios y acompaña las jugadas ofensivas.",
    "Precisión al recibir, amortiguar y controlar el balón, incluso en pases fuertes o balones divididos.",
    "Habilidad para conducir el balón en carrera y superar rivales en el uno contra uno.",
    "Capacidad para girar y proteger el balón en espacios reducidos a baja velocidad.",
    "Precisión y calidad en los pases cortos y rasos a ras de césped.",
    "Precisión en centros, cambios de frente y pases largos elevados.",
    "Puntería y efectividad al rematar a portería dentro y fuera del área.",
    "Precisión y potencia en los remates y despejes de cabeza.",
    "Precisión en tiros libres, penales y lanzamientos de esquina.",
    "Efecto (rosca) que puede imprimir el jugador en disparos, centros y tiros libres.",
    "Velocidad máxima corriendo en espacios abiertos.",
    "Rapidez para arrancar desde parado y alcanzar la velocidad máxima.",
    "Fuerza y velocidad con la que sale el balón al disparar o despejar.",
    "Altura que alcanza el jugador al saltar en duelos aéreos.",
    "Fuerza corporal para ganar choques, aguantar marcas y proteger el balón.",
    "Estabilidad para evitar caer o desequilibrarse al recibir cargas o regatear.",
    "Resistencia física; determina qué tan lento se cansa durante el partido.",
    "Qué tan rápido reacciona al defender, se posiciona y corta líneas de pase.",
    "Efectividad y limpieza al quitar el balón mediante entradas y anticipaciones.",
    "Intensidad con la que presiona y va a disputar cada balón dividido.",
    "Reacción y colocación del portero ante remates y centros rivales.",
    "Capacidad del portero para atrapar el balón con seguridad sin dar rebote.",
    "Habilidad del portero para despejar balones peligrosos lejos de zonas de remate.",
    "Velocidad de reacción del portero ante tiros cercanos o desvíos imprevistos.",
    "Alcance del portero para estirarse y cubrir los ángulos de la portería.",
)

ABILITY_TIPS_EN = (
    "How quickly the player reacts when attacking, finds space, and makes offensive runs.",
    "Accuracy when receiving, trapping, and controlling the ball.",
    "Ability to carry the ball at speed and beat opponents 1v1.",
    "Ability to turn and shield the ball in tight spaces at low speed.",
    "Accuracy of short and ground passes.",
    "Accuracy of crosses, long balls, and lofted passes.",
    "Accuracy and composure when shooting on goal.",
    "Accuracy and power of headers.",
    "Accuracy on free kicks, penalties, and corners.",
    "Amount of curl/bend applied to shots, crosses, and set pieces.",
    "Top sprint speed over open ground.",
    "How quickly the player reaches top speed from a standstill.",
    "Power and velocity of shots and clearances.",
    "Maximum height reached when jumping for aerial duels.",
    "Body strength to win physical challenges and shield the ball.",
    "Ability to stay on their feet under physical contact and quick turns.",
    "Physical endurance; determines how slowly energy drains during a match.",
    "How quickly the player reacts when defending and reads passing lanes.",
    "Effectiveness at tackling and winning the ball back cleanly.",
    "Intensity when pressing and contesting loose balls.",
    "Goalkeeper positioning and reaction to incoming shots and crosses.",
    "Goalkeeper's ability to catch shots cleanly without spilling rebounds.",
    "Goalkeeper's ability to parry/clear dangerous shots to safe areas.",
    "Goalkeeper's reaction speed to close-range shots and deflections.",
    "Goalkeeper's reach to cover the corners of the goal.",
)

SKILL_NAMES_ES = (
    "Bicicleta", "Doble toque", "Elástica", "Ruleta marsellesa", "Sombrero", "Amago por detrás y giro",
    "Recorte y giro", "Pase sin mirar / Scotch", "Pisar el balón", "Cabeceador", "Disparo lejano con rosca",
    "Vaselina / Sombrerito", "Tiro de larga distancia", "Tiro con empeine (Knuckle)", "Tiro descendente", "Tiro ascendente",
    "Finalización acrobática", "Taconazo", "Remate al primer toque", "Pase al primer toque", "Pase en profundidad",
    "Pase medido", "Centro con rosca", "Exterior / Tres dedos", "Rabona", "Pase sin mirar", "Pase bombeado bajo",
    "Saque bajo (POR)", "Saque largo alto (POR)", "Saque de banda largo", "Saque largo con la mano (POR)", "Especialista en penales", "Parapenales (POR)",
    "Malicia / Simulación", "Marcaje al hombre", "Retroceso defensivo", "Interceptador", "Despeje acrobático", "Capitanía",
    "Revulsivo (Super-Sub)", "Espíritu de lucha", "Regateador (COM)", "Carrera laberíntica (COM)", "Bala veloz (COM)", "Carrera incisiva (COM)",
    "Experto en pases largos (COM)", "Centro anticipado (COM)", "Tirador lejano (COM)",
)

SKILL_TIPS_ES = (
    "Permite realizar bicicletas con mayor fluidez y velocidad.",
    "Permite ejecutar el doble toque (croqueta) rápido para esquivar rivales.",
    "Permite hacer la elástica (flip flap) para desbordar en corto.",
    "Permite ejecutar la ruleta marsellesa con mayor precisión.",
    "Facilita hacer sombreros por encima del rival al recibir balones altos.",
    "Permite engañar pasando el balón por detrás del pie de apoyo y girar.",
    "Permite recortar hacia adentro con un cambio brusco de dirección.",
    "Permite hacer amagos laterales rápidos con el interior y exterior.",
    "Mejora el control pisando el balón y los giros en corto.",
    "Mejora la precisión y la potencia en los remates de cabeza.",
    "Aumenta la precisión en disparos con rosca desde fuera del área.",
    "Mejora la precisión al definir picando el balón por encima del portero.",
    "Aumenta la precisión en disparos potentes desde larga distancia.",
    "Permite ejecutar tiros secos sin efecto (knuckle shot) impredecibles.",
    "Permite disparar balones que caen bruscamente tras pasar la barrera.",
    "Permite disparos rasos que suben con violencia hacia el arco.",
    "Permite rematar de volea, chilena o en posiciones forzadas con precisión.",
    "Permite dar pases y rematar de tacón con mayor precisión.",
    "Mejora la precisión al rematar de primera sin controlar antes.",
    "Mejora la precisión y velocidad en pases al primer toque.",
    "Aumenta la precisión y el efecto en pases filtrados al espacio.",
    "Aplica efecto de retroceso a los pases largos para que el compañero controle mejor.",
    "Centros muy precisos y con rosca desde las bandas.",
    "Permite golpear con el exterior del pie bueno evitando usar el pie malo.",
    "Permite ejecutar centros y disparos de rabona.",
    "Engaña a la defensa mirando hacia un lado mientras pasa hacia otro.",
    "Permite enviar pases largos tensos y a baja altura con precisión.",
    "Permite al portero sacar con volea baja y rápida para contragolpear.",
    "Permite al portero despejar con patadas altas y muy largas.",
    "Aumenta notablemente el alcance de los saques de banda.",
    "Permite al portero lanzar el balón muy lejos con la mano.",
    "Aumenta la precisión y calma al patear penales.",
    "Mejora los reflejos del portero para atajar penales.",
    "Aumenta la probabilidad de conseguir faltas en el contacto con rivales.",
    "Mejora el seguimiento pegado y constante sobre el delantero rival.",
    "Hace que jugadores ofensivos bajen a presionar y ayudar en defensa.",
    "Mejora la capacidad de cortar pases rivales automáticamente.",
    "Permite despejar balones peligrosos en posiciones acrobáticas o forzadas.",
    "Reduce el cansancio del equipo cuando el jugador lleva el brazalete de capitán.",
    "Aumenta las habilidades del jugador cuando entra desde el banco en el segundo tiempo.",
    "Rinde mejor bajo presión y sufre menos penalización por fatiga.",
    "Estilo IA: tiende a intentar regates y filigranas con frecuencia.",
    "Estilo IA: conduce el balón penetrando por el centro con giros rápidos.",
    "Estilo IA: busca sprints largos en carrera para superar a la defensa.",
    "Estilo IA: recorta desde la banda hacia el centro buscando disparo o pase.",
    "Estilo IA: busca frecuentemente pases largos y cambios de frente.",
    "Estilo IA: suele mandar centros anticipados antes de llegar a línea de fondo.",
    "Estilo IA: intenta disparos desde fuera del área en cuanto tiene espacio.",
)

SKILL_TIPS_EN = (
    "Enables faster, smoother Scissors Feint dribbles.",
    "Enables quick Double Touch (La Croqueta) dribbles past defenders.",
    "Enables Flip Flap (Elastico) skill moves.",
    "Enables smoother Marseille Turn spins.",
    "Improves flicking the ball over opponents with Sombrero moves.",
    "Enables Cross Over Turn fakes behind the standing leg.",
    "Enables sharp Cut Behind & Turn directional changes.",
    "Enables quick Scotch Move lateral feints.",
    "Improves ball control and turns when stepping on the ball.",
    "Increases accuracy and downward power of headers.",
    "Improves accuracy on curled shots from outside the box.",
    "Improves accuracy on chipped shots over the goalkeeper.",
    "Improves accuracy on powerful long-range shots.",
    "Enables unpredictable knuckle shots with little spin.",
    "Enables dipping shots that drop sharply over the wall.",
    "Enables rising shots that climb violently toward the top corners.",
    "Improves finishing on volleys, bicycle kicks, and off-balance shots.",
    "Improves accuracy of backheel passes and shots.",
    "Improves accuracy when shooting first-time without taking a touch.",
    "Improves accuracy and tempo of one-touch passes.",
    "Adds accuracy and curve to through balls into space.",
    "Adds backspin to lofted passes so teammates can control them easily.",
    "Produces highly accurate, curved crosses from wide areas.",
    "Enables outside-of-the-boot passes and shots to avoid the weak foot.",
    "Enables Rabona crosses and shots.",
    "Disguises passes by looking away from the target.",
    "Enables fast, low-trajectory lofted passes.",
    "Allows the goalkeeper to launch low, fast punts for counter-attacks.",
    "Allows the goalkeeper to kick high, long clearances.",
    "Significantly increases throw-in distance.",
    "Allows the goalkeeper to throw the ball much farther.",
    "Improves accuracy and composure on penalty kicks.",
    "Improves the goalkeeper's ability to save penalties.",
    "Increases the chance of winning free kicks from physical challenges.",
    "Improves tight man-to-man marking against opposing attackers.",
    "Encourages attacking players to press and track back defensively.",
    "Improves ability to intercept opposing passes.",
    "Allows clearing dangerous balls from awkward or acrobatic positions.",
    "Reduces teammate fatigue when this player is team captain.",
    "Boosts abilities when brought on as a second-half substitute.",
    "Performs better under pressure and resists fatigue penalties.",
    "COM style: frequently attempts tricks and skill moves.",
    "COM style: dribbles into tight central areas with sharp turns.",
    "COM style: uses explosive sprints to beat defenders.",
    "COM style: cuts inside from the flank toward goal.",
    "COM style: frequently looks for long passes and switches of play.",
    "COM style: delivers early crosses before reaching the byline.",
    "COM style: shoots from long range whenever space opens up.",
)

POSITION_LEGEND_ES = (
    "Compatibilidad por posición:  "
    "A (2) = Natural (100% de rendimiento, sin penalización)  •  "
    "B (1) = Compatible / Secundaria (ligera penalización)  •  "
    "C (0) = No domina (fuera de posición, pierde rendimiento)."
)

POSITION_LEGEND_EN = (
    "Position compatibility:  "
    "A (2) = Natural (100% rating, no penalty)  •  "
    "B (1) = Playable / Secondary (slight rating penalty)  •  "
    "C (0) = Unfamiliar (out of position, significant penalty)."
)

POSITION_TOOLTIP_ES = (
    "A (2): Posición natural (rinde al 100%)\n"
    "B (1): Posición secundaria (ligera penalización)\n"
    "C (0): No domina esta posición (pierde rendimiento)"
)

POSITION_TOOLTIP_EN = (
    "A (2): Natural position (100% performance)\n"
    "B (1): Secondary position (slight penalty)\n"
    "C (0): Unfamiliar position (reduced performance)"
)

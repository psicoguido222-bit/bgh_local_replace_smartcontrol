/*
 * BGH Climate Card para Home Assistant
 * Termostato al estilo de Home Assistant, con el arco en escala de color
 * (azul, verde, rojo), barra de temperatura actual de -5 a 45 °C y los
 * botones de las funciones del aire BGH.
 *
 *   type: custom:bgh-climate-card
 *   entity: climate.aire_living
 *   # opcionales:
 *   name: Aire Living
 *   min_temp: 17            # escala del arco (por defecto 17 a 30, la del control BGH)
 *   max_temp: 30
 *   bar_min: -5             # escala de la barra de temperatura actual
 *   bar_max: 45
 *   turbo_preset: boost     # preset que funciona como turbo
 *   turbo_modes: [cool]     # modos en los que turbo está disponible
 *   eco: binary_sensor.aire_bgh_eco     # funciones extra: switch, input_boolean o button
 *   sleep: binary_sensor.aire_bgh_sleep # (se pueden tocar), o binary_sensor (solo muestran
 *   led: binary_sensor.aire_bgh_display #  el estado, como los de BGH Local)
 *   direct: button.aire_bgh_direct
 *   wifi: sensor.aire_bgh_senal_wifi    # red y señal WiFi al pie (BGH Local)
 */
const VERSION = "2.4.0";
const ICONS = {"mdiSnowflake":"M20.79,13.95L18.46,14.57L16.46,13.44V10.56L18.46,9.43L20.79,10.05L21.31,8.12L19.54,7.65L20,5.88L18.07,5.36L17.45,7.69L15.45,8.82L13,7.38V5.12L14.71,3.41L13.29,2L12,3.29L10.71,2L9.29,3.41L11,5.12V7.38L8.5,8.82L6.5,7.69L5.92,5.36L4,5.88L4.47,7.65L2.7,8.12L3.22,10.05L5.55,9.43L7.55,10.56V13.45L5.55,14.58L3.22,13.96L2.7,15.89L4.47,16.36L4,18.12L5.93,18.64L6.55,16.31L8.55,15.18L11,16.62V18.88L9.29,20.59L10.71,22L12,20.71L13.29,22L14.7,20.59L13,18.88V16.62L15.5,15.17L17.5,16.3L18.12,18.63L20,18.12L19.53,16.35L21.3,15.88L20.79,13.95M9.5,10.56L12,9.11L14.5,10.56V13.44L12,14.89L9.5,13.44V10.56Z","mdiWhiteBalanceSunny":"M3.55 19.09L4.96 20.5L6.76 18.71L5.34 17.29M12 6C8.69 6 6 8.69 6 12S8.69 18 12 18 18 15.31 18 12C18 8.68 15.31 6 12 6M20 13H23V11H20M17.24 18.71L19.04 20.5L20.45 19.09L18.66 17.29M20.45 5L19.04 3.6L17.24 5.39L18.66 6.81M13 1H11V4H13M6.76 5.39L4.96 3.6L3.55 5L5.34 6.81L6.76 5.39M1 13H4V11H1M13 20H11V23H13","mdiWaterPercent":"M12,3.25C12,3.25 6,10 6,14C6,17.32 8.69,20 12,20A6,6 0 0,0 18,14C18,10 12,3.25 12,3.25M14.47,9.97L15.53,11.03L9.53,17.03L8.47,15.97M9.75,10A1.25,1.25 0 0,1 11,11.25A1.25,1.25 0 0,1 9.75,12.5A1.25,1.25 0 0,1 8.5,11.25A1.25,1.25 0 0,1 9.75,10M14.25,14.5A1.25,1.25 0 0,1 15.5,15.75A1.25,1.25 0 0,1 14.25,17A1.25,1.25 0 0,1 13,15.75A1.25,1.25 0 0,1 14.25,14.5Z","mdiFan":"M12,11A1,1 0 0,0 11,12A1,1 0 0,0 12,13A1,1 0 0,0 13,12A1,1 0 0,0 12,11M12.5,2C17,2 17.11,5.57 14.75,6.75C13.76,7.24 13.32,8.29 13.13,9.22C13.61,9.42 14.03,9.73 14.35,10.13C18.05,8.13 22.03,8.92 22.03,12.5C22.03,17 18.46,17.1 17.28,14.73C16.78,13.74 15.72,13.3 14.79,13.11C14.59,13.59 14.28,14 13.88,14.34C15.87,18.03 15.08,22 11.5,22C7,22 6.91,18.42 9.27,17.24C10.25,16.75 10.69,15.71 10.89,14.79C10.4,14.59 9.97,14.27 9.65,13.87C5.96,15.85 2,15.07 2,11.5C2,7 5.56,6.89 6.74,9.26C7.24,10.25 8.29,10.68 9.22,10.87C9.41,10.39 9.73,9.97 10.14,9.65C8.15,5.96 8.94,2 12.5,2Z","mdiAutorenew":"M12,6V9L16,5L12,1V4A8,8 0 0,0 4,12C4,13.57 4.46,15.03 5.24,16.26L6.7,14.8C6.25,13.97 6,13 6,12A6,6 0 0,1 12,6M18.76,7.74L17.3,9.2C17.74,10.04 18,11 18,12A6,6 0 0,1 12,18V15L8,19L12,23V20A8,8 0 0,0 20,12C20,10.43 19.54,8.97 18.76,7.74Z","mdiThermometer":"M15 13V5A3 3 0 0 0 9 5V13A5 5 0 1 0 15 13M12 4A1 1 0 0 1 13 5V8H11V5A1 1 0 0 1 12 4Z","mdiArrowOscillating":"M6 14H9L5 18L1 14H4C4 11.3 5.7 6.6 11 6.1V8.1C7.6 8.6 6 11.9 6 14M20 14C20 11.3 18.3 6.6 13 6.1V8.1C16.4 8.7 18 11.9 18 14H15L19 18L23 14H20Z","mdiFanPlus":"M13 19C13 17.59 13.5 16.3 14.3 15.28C14.17 14.97 14.03 14.65 13.86 14.34C14.26 14 14.57 13.59 14.77 13.11C15.26 13.21 15.78 13.39 16.25 13.67C17.07 13.25 18 13 19 13C20.05 13 21.03 13.27 21.89 13.74C21.95 13.37 22 12.96 22 12.5C22 8.92 18.03 8.13 14.33 10.13C14 9.73 13.59 9.42 13.11 9.22C13.3 8.29 13.74 7.24 14.73 6.75C17.09 5.57 17 2 12.5 2C8.93 2 8.14 5.96 10.13 9.65C9.72 9.97 9.4 10.39 9.21 10.87C8.28 10.68 7.23 10.25 6.73 9.26C5.56 6.89 2 7 2 11.5C2 15.07 5.95 15.85 9.64 13.87C9.96 14.27 10.39 14.59 10.88 14.79C10.68 15.71 10.24 16.75 9.26 17.24C6.9 18.42 7 22 11.5 22C12.31 22 13 21.78 13.5 21.41C13.19 20.67 13 19.86 13 19M12 13C11.43 13 11 12.55 11 12S11.43 11 12 11C12.54 11 13 11.45 13 12S12.54 13 12 13M20 15V18H23V20H20V23H18V20H15V18H18V15H20Z","mdiFanAuto":"M12.5 2C8.93 2 8.14 5.96 10.13 9.65C9.72 9.97 9.4 10.39 9.21 10.87C8.28 10.68 7.23 10.25 6.73 9.26C5.56 6.89 2 7 2 11.5C2 15.07 5.95 15.85 9.64 13.87C9.96 14.27 10.39 14.59 10.88 14.79C10.68 15.71 10.24 16.75 9.26 17.24C6.9 18.42 7 22 11.5 22C12.31 22 13 21.78 13.5 21.41C13.19 20.67 13 19.86 13 19C13 17.59 13.5 16.3 14.3 15.28C14.17 14.97 14.03 14.65 13.86 14.34C14.26 14 14.57 13.59 14.77 13.11C15.26 13.21 15.78 13.39 16.25 13.67C17.07 13.25 18 13 19 13C20.05 13 21.03 13.27 21.89 13.74C21.95 13.37 22 12.96 22 12.5C22 8.92 18.03 8.13 14.33 10.13C14 9.73 13.59 9.42 13.11 9.22C13.3 8.29 13.74 7.24 14.73 6.75C17.09 5.57 17 2 12.5 2M12 11C12.54 11 13 11.45 13 12C13 12.55 12.54 13 12 13C11.43 13 11 12.55 11 12C11 11.45 11.43 11 12 11M18 15C16.89 15 16 15.9 16 17V23H18V21H20V23H22V17C22 15.9 21.1 15 20 15M18 17H20V19H18Z","mdiPower":"M16.56,5.44L15.11,6.89C16.84,7.94 18,9.83 18,12A6,6 0 0,1 12,18A6,6 0 0,1 6,12C6,9.83 7.16,7.94 8.88,6.88L7.44,5.44C5.36,6.88 4,9.28 4,12A8,8 0 0,0 12,20A8,8 0 0,0 20,12C20,9.28 18.64,6.88 16.56,5.44M13,3H11V13H13","mdiLeaf":"M17,8C8,10 5.9,16.17 3.82,21.34L5.71,22L6.66,19.7C7.14,19.87 7.64,20 8,20C19,20 22,3 22,3C21,5 14,5.25 9,6.25C4,7.25 2,11.5 2,13.5C2,15.5 3.75,17.25 3.75,17.25C7,8 17,8 17,8Z","mdiPowerSleep":"M18.73,18C15.4,21.69 9.71,22 6,18.64C2.33,15.31 2.04,9.62 5.37,5.93C6.9,4.25 9,3.2 11.27,3C7.96,6.7 8.27,12.39 12,15.71C13.63,17.19 15.78,18 18,18C18.25,18 18.5,18 18.73,18Z","mdiLedOn":"M11,0V4H13V0H11M18.3,2.29L15.24,5.29L16.64,6.71L19.7,3.71L18.3,2.29M5.71,2.29L4.29,3.71L7.29,6.71L8.71,5.29L5.71,2.29M12,6A4,4 0 0,0 8,10V16H6V18H9V23H11V18H13V23H15V18H18V16H16V10A4,4 0 0,0 12,6M2,9V11H6V9H2M18,9V11H22V9H18Z","mdiArrowUpDown":"M17.45,17.55L12,23L6.55,17.55L7.96,16.14L11,19.17V4.83L7.96,7.86L6.55,6.45L12,1L17.45,6.45L16.04,7.86L13,4.83V19.17L16.04,16.14L17.45,17.55Z","mdiMinus":"M19,13H5V11H19V13Z","mdiPlus":"M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z","mdiChevronDown":"M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z","mdiThermostat":"M16.95,16.95L14.83,14.83C15.55,14.1 16,13.1 16,12C16,11.26 15.79,10.57 15.43,10L17.6,7.81C18.5,9 19,10.43 19,12C19,13.93 18.22,15.68 16.95,16.95M12,5C13.57,5 15,5.5 16.19,6.4L14,8.56C13.43,8.21 12.74,8 12,8A4,4 0 0,0 8,12C8,13.1 8.45,14.1 9.17,14.83L7.05,16.95C5.78,15.68 5,13.93 5,12A7,7 0 0,1 12,5M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,6.47 17.5,2 12,2Z","mdiFanSpeed1":"M13 19C13 17.59 13.5 16.3 14.3 15.28C14.17 14.97 14.03 14.65 13.86 14.34C14.26 14 14.57 13.59 14.77 13.11C15.26 13.21 15.78 13.39 16.25 13.67C17.07 13.25 18 13 19 13C20.05 13 21.03 13.27 21.89 13.74C21.95 13.37 22 12.96 22 12.5C22 8.92 18.03 8.13 14.33 10.13C14 9.73 13.59 9.42 13.11 9.22C13.3 8.29 13.74 7.24 14.73 6.75C17.09 5.57 17 2 12.5 2C8.93 2 8.14 5.96 10.13 9.65C9.72 9.97 9.4 10.39 9.21 10.87C8.28 10.68 7.23 10.25 6.73 9.26C5.56 6.89 2 7 2 11.5C2 15.07 5.95 15.85 9.64 13.87C9.96 14.27 10.39 14.59 10.88 14.79C10.68 15.71 10.24 16.75 9.26 17.24C6.9 18.42 7 22 11.5 22C12.31 22 13 21.78 13.5 21.41C13.19 20.67 13 19.86 13 19M12 13C11.43 13 11 12.55 11 12S11.43 11 12 11C12.54 11 13 11.45 13 12S12.54 13 12 13M17 15V17H18V23H20V15H17Z","mdiFanSpeed2":"M13 19C13 17.59 13.5 16.3 14.3 15.28C14.17 14.97 14.03 14.65 13.86 14.34C14.26 14 14.57 13.59 14.77 13.11C15.26 13.21 15.78 13.39 16.25 13.67C17.07 13.25 18 13 19 13C20.05 13 21.03 13.27 21.89 13.74C21.95 13.37 22 12.96 22 12.5C22 8.92 18.03 8.13 14.33 10.13C14 9.73 13.59 9.42 13.11 9.22C13.3 8.29 13.74 7.24 14.73 6.75C17.09 5.57 17 2 12.5 2C8.93 2 8.14 5.96 10.13 9.65C9.72 9.97 9.4 10.39 9.21 10.87C8.28 10.68 7.23 10.25 6.73 9.26C5.56 6.89 2 7 2 11.5C2 15.07 5.95 15.85 9.64 13.87C9.96 14.27 10.39 14.59 10.88 14.79C10.68 15.71 10.24 16.75 9.26 17.24C6.9 18.42 7 22 11.5 22C12.31 22 13 21.78 13.5 21.41C13.19 20.67 13 19.86 13 19M12 13C11.43 13 11 12.55 11 12S11.43 11 12 11C12.54 11 13 11.45 13 12S12.54 13 12 13M16 15V17H19V18H18C16.9 18 16 18.9 16 20V23H21V21H18V20H19C20.11 20 21 19.11 21 18V17C21 15.9 20.11 15 19 15H16Z","mdiFanSpeed3":"M13 19C13 17.59 13.5 16.3 14.3 15.28C14.17 14.97 14.03 14.65 13.86 14.34C14.26 14 14.57 13.59 14.77 13.11C15.26 13.21 15.78 13.39 16.25 13.67C17.07 13.25 18 13 19 13C20.05 13 21.03 13.27 21.89 13.74C21.95 13.37 22 12.96 22 12.5C22 8.92 18.03 8.13 14.33 10.13C14 9.73 13.59 9.42 13.11 9.22C13.3 8.29 13.74 7.24 14.73 6.75C17.09 5.57 17 2 12.5 2C8.93 2 8.14 5.96 10.13 9.65C9.72 9.97 9.4 10.39 9.21 10.87C8.28 10.68 7.23 10.25 6.73 9.26C5.56 6.89 2 7 2 11.5C2 15.07 5.95 15.85 9.64 13.87C9.96 14.27 10.39 14.59 10.88 14.79C10.68 15.71 10.24 16.75 9.26 17.24C6.9 18.42 7 22 11.5 22C12.31 22 13 21.78 13.5 21.41C13.19 20.67 13 19.86 13 19M12 13C11.43 13 11 12.55 11 12S11.43 11 12 11C12.54 11 13 11.45 13 12S12.54 13 12 13M21 21V20.5C21 19.67 20.33 19 19.5 19C20.33 19 21 18.33 21 17.5V17C21 15.89 20.1 15 19 15H16V17H19V18H17V20H19V21H16V23H19C20.11 23 21 22.11 21 21","mdiFire":"M17.66 11.2C17.43 10.9 17.15 10.64 16.89 10.38C16.22 9.78 15.46 9.35 14.82 8.72C13.33 7.26 13 4.85 13.95 3C13 3.23 12.17 3.75 11.46 4.32C8.87 6.4 7.85 10.07 9.07 13.22C9.11 13.32 9.15 13.42 9.15 13.55C9.15 13.77 9 13.97 8.8 14.05C8.57 14.15 8.33 14.09 8.14 13.93C8.08 13.88 8.04 13.83 8 13.76C6.87 12.33 6.69 10.28 7.45 8.64C5.78 10 4.87 12.3 5 14.47C5.06 14.97 5.12 15.47 5.29 15.97C5.43 16.57 5.7 17.17 6 17.7C7.08 19.43 8.95 20.67 10.96 20.92C13.1 21.19 15.39 20.8 17.03 19.32C18.86 17.66 19.5 15 18.56 12.72L18.43 12.46C18.22 12 17.66 11.2 17.66 11.2M14.5 17.5C14.22 17.74 13.76 18 13.4 18.1C12.28 18.5 11.16 17.94 10.5 17.28C11.69 17 12.4 16.12 12.61 15.23C12.78 14.43 12.46 13.77 12.33 13C12.21 12.26 12.23 11.63 12.5 10.94C12.69 11.32 12.89 11.7 13.13 12C13.9 13 15.11 13.44 15.37 14.8C15.41 14.94 15.43 15.08 15.43 15.23C15.46 16.05 15.1 16.95 14.5 17.5H14.5Z","mdiThermostatAuto":"M12 2C6.5 2 2 6.5 2 12S6.5 22 12 22C12.4 22 12.7 22 13.1 21.9L15.4 15.3L14.8 14.7C15.5 14 16 13 16 11.9C16 11.2 15.8 10.5 15.4 9.9L17.6 7.7C18.5 9 19 10.4 19 12H20C20.3 12 20.6 12.1 20.8 12.2C20.8 12.2 20.9 12.2 20.9 12.3C21.3 12.5 21.7 12.9 21.9 13.4C22 12.9 22 12.5 22 12C22 6.5 17.5 2 12 2M14 8.6C13.4 8.2 12.7 8 12 8C9.8 8 8 9.8 8 12C8 13.1 8.4 14.1 9.2 14.8L7.1 16.9C5.8 15.7 5 13.9 5 12C5 8.1 8.1 5 12 5C13.6 5 15 5.5 16.2 6.4L14 8.6M20 14H18L14.8 23H16.7L17.4 21H20.6L21.3 23H23.2L20 14M17.8 19.7L19 16L20.2 19.7H17.8Z","mdiCheck":"M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z","mdiWifiStrength1":"M12,3C7.79,3 3.7,4.41 0.38,7C4.41,12.06 7.89,16.37 12,21.5C16.08,16.42 20.24,11.24 23.65,7C20.32,4.41 16.22,3 12,3M12,5C15.07,5 18.09,5.86 20.71,7.45L15.61,13.81C14.5,13.28 13.25,13 12,13C10.75,13 9.5,13.28 8.39,13.8L3.27,7.44C5.91,5.85 8.93,5 12,5Z","mdiWifiStrength2":"M12,3C7.79,3 3.7,4.41 0.38,7C4.41,12.06 7.89,16.37 12,21.5C16.08,16.42 20.24,11.24 23.65,7C20.32,4.41 16.22,3 12,3M12,5C15.07,5 18.09,5.86 20.71,7.45L17.5,11.43C16.26,10.74 14.37,10 12,10C9.62,10 7.74,10.75 6.5,11.43L3.27,7.44C5.91,5.85 8.93,5 12,5Z","mdiWifiStrength3":"M12,3C7.79,3 3.7,4.41 0.38,7C4.41,12.06 7.89,16.37 12,21.5C16.08,16.42 20.24,11.24 23.65,7C20.32,4.41 16.22,3 12,3M12,5C15.07,5 18.09,5.86 20.71,7.45L18.77,9.88C17.26,9 14.88,8 12,8C9,8 6.68,9 5.21,9.84L3.27,7.44C5.91,5.85 8.93,5 12,5Z","mdiWifiStrength4":"M12,3C7.79,3 3.7,4.41 0.38,7C4.41,12.06 7.89,16.37 12,21.5C16.08,16.42 20.24,11.24 23.65,7C20.32,4.41 16.22,3 12,3Z","mdiWifiStrengthOutline":"M12,3C7.79,3 3.7,4.41 0.38,7H0.36C4.24,11.83 8.13,16.66 12,21.5C15.89,16.66 19.77,11.83 23.64,7H23.65C20.32,4.41 16.22,3 12,3M12,5C15.07,5 18.09,5.86 20.71,7.45L12,18.3L3.27,7.44C5.9,5.85 8.92,5 12,5Z","mdiWifiOff":"M2.28,3L1,4.27L2.47,5.74C2.04,6 1.61,6.29 1.2,6.6L3,9C3.53,8.6 4.08,8.25 4.66,7.93L6.89,10.16C6.15,10.5 5.44,10.91 4.8,11.4L6.6,13.8C7.38,13.22 8.26,12.77 9.2,12.47L11.75,15C10.5,15.07 9.34,15.5 8.4,16.2L12,21L14.46,17.73L17.74,21L19,19.72M12,3C9.85,3 7.8,3.38 5.9,4.07L8.29,6.47C9.5,6.16 10.72,6 12,6C15.38,6 18.5,7.11 21,9L22.8,6.6C19.79,4.34 16.06,3 12,3M12,9C11.62,9 11.25,9 10.88,9.05L14.07,12.25C15.29,12.53 16.43,13.07 17.4,13.8L19.2,11.4C17.2,9.89 14.7,9 12,9Z"};

const MODES = {
  off: { label: "Apagado", icon: "mdiPower" },
  cool: { label: "Frío", icon: "mdiSnowflake" },
  heat: { label: "Calor", icon: "mdiFire" },
  dry: { label: "Deshumidificar", icon: "mdiWaterPercent" },
  fan_only: { label: "Ventilación", icon: "mdiFan" },
  auto: { label: "Automático", icon: "mdiThermostatAuto" },
  heat_cool: { label: "Automático", icon: "mdiThermostatAuto" },
};
const FANS = {
  low: { label: "Bajo", icon: "mdiFanSpeed1" },
  medium: { label: "Medio", icon: "mdiFanSpeed2" },
  mid: { label: "Medio", icon: "mdiFanSpeed2" },
  middle: { label: "Medio", icon: "mdiFanSpeed2" },
  high: { label: "Alto", icon: "mdiFanSpeed3" },
  auto: { label: "Automático", icon: "mdiFanAuto" },
};
const EXTRAS = [
  { key: "eco", label: "Eco", icon: "mdiLeaf" },
  { key: "sleep", label: "Sleep", icon: "mdiPowerSleep" },
  { key: "led", label: "Display", icon: "mdiLedOn" },
  { key: "direct", label: "Direct", icon: "mdiArrowUpDown" },
];
// Barra de temperatura actual (-5 a 45 °C)
const BAR_STOPS = [
  [-5, "#2b5d9c"], [0, "#2f7594"], [5, "#3a8c90"], [10, "#4fa88c"],
  [15, "#6fc48c"], [20, "#93dc87"], [25, "#a3ad6c"], [30, "#b8805a"],
  [35, "#d4563c"], [40, "#e8302a"], [45, "#ff0000"],
];
// Arco del termostato: azul, verde, rojo
const ARC_COLORS = [[0, [30, 136, 229]], [0.5, [67, 176, 71]], [1, [229, 57, 53]]];
const A0 = -135, A1 = 135, R = 80, CX = 100, CY = 100;

const svg = (name, cls = "") =>
  `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name] || ""}"/></svg>`;
const num = (v) => v !== undefined && v !== null && v !== "" && !Number.isNaN(Number(v));
const fmt = (v) => (num(v) ? Number(v).toLocaleString("es-AR", { maximumFractionDigits: 1 }) : "–");
const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const pt = (a, r = R) => {
  const rad = (a * Math.PI) / 180;
  return [CX + r * Math.sin(rad), CY - r * Math.cos(rad)];
};
const arcPath = (a, b, r = R) => {
  const [x1, y1] = pt(a, r), [x2, y2] = pt(b, r);
  return `M${x1.toFixed(2)} ${y1.toFixed(2)}A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
};
const arcColor = (f) => {
  f = clamp(f, 0, 1);
  let i = 0;
  while (i < ARC_COLORS.length - 2 && f > ARC_COLORS[i + 1][0]) i++;
  const [f0, c0] = ARC_COLORS[i], [f1, c1] = ARC_COLORS[i + 1];
  const t = (f - f0) / (f1 - f0);
  return `rgb(${c0.map((c, k) => Math.round(c + (c1[k] - c) * t)).join(",")})`;
};

const STYLE = `
:host{display:block;--acc:var(--bgh-accent,var(--primary-color,#03a9f4));--ink:var(--primary-text-color,#1b2230);--soft:var(--secondary-text-color,#5f6b7a);--chip:var(--bgh-chip,rgba(127,127,127,.13))}
.card{background:var(--ha-card-background,var(--card-background-color,#fff));color:var(--ink);border-radius:var(--ha-card-border-radius,14px);box-shadow:var(--ha-card-box-shadow,0 2px 6px rgba(0,0,0,.12));border:var(--ha-card-border-width,0) solid var(--ha-card-border-color,transparent);padding:16px;font-family:var(--primary-font-family,Roboto,system-ui,sans-serif)}
svg{width:24px;height:24px;fill:currentColor;flex:none}
button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer;-webkit-tap-highlight-color:transparent}
button:focus-visible,.dial:focus-visible{outline:2px solid var(--acc);outline-offset:3px}
button:disabled{cursor:default;opacity:.4}
.head{display:flex;align-items:center;gap:12px}
.name{flex:1;font-size:18px;font-weight:600;line-height:1.25;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pwr{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;background:var(--chip);color:var(--soft)}
.pwr.on{background:var(--acc);color:#fff}
.now{text-align:center;margin-top:8px}
.lbl{font-size:15px;color:var(--soft)}
.big{font-size:30px;font-weight:500;line-height:1.2}
.bar{position:relative;margin:30px 4px 0}
.track{height:12px;border-radius:6px}
.ticks{position:relative;height:18px;margin-top:4px;font-size:12px;color:var(--soft)}
.ticks span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.mark{position:absolute;top:-5px;height:22px;width:4px;margin-left:-2px;border-radius:2px;background:var(--ink);box-shadow:0 0 0 2px var(--ha-card-background,var(--card-background-color,#fff));transition:left .4s}
.tip{position:absolute;bottom:calc(100% + 3px);left:50%;transform:translateX(-50%);font-size:12px;font-weight:600;white-space:nowrap;background:var(--ink);color:var(--ha-card-background,var(--card-background-color,#fff));padding:1px 6px;border-radius:6px}
.dialwrap{position:relative;width:min(300px,86%);margin:18px auto 0}
.dial{display:block;width:100%;height:auto;touch-action:none;border-radius:50%;overflow:visible}
.off .seg{opacity:.28}
.mid{position:absolute;inset:0;display:grid;place-content:center;text-align:center;pointer-events:none}
.mode{font-size:17px;font-weight:600}
.setp{font-size:64px;font-weight:400;line-height:1;margin-top:6px}
.setp sup{font-size:22px;vertical-align:top;margin-left:2px;position:relative;top:8px}
.pm{display:flex;justify-content:center;gap:28px;margin-top:-28px;position:relative}
.pm button{width:52px;height:52px;border-radius:50%;border:1px solid var(--divider-color,rgba(127,127,127,.45));display:grid;place-items:center}
.chips{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:22px}
.chips.x{grid-template-columns:repeat(3,minmax(0,1fr));margin-top:10px}
.chip{display:flex;align-items:center;gap:10px;min-height:56px;padding:8px 12px;border-radius:16px;background:var(--chip);text-align:start}
.chip .t{display:grid;min-width:0;line-height:1.25}
.chip .t b{font-size:14px;font-weight:500;color:var(--soft);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip .t span{font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip.on{background:color-mix(in srgb,var(--acc) 22%,transparent)}
.chip.on svg{color:var(--acc)}
.chip.ro{cursor:default}
.foot{display:flex;align-items:center;justify-content:center;gap:6px;margin-top:14px;font-size:12px;color:var(--soft);opacity:.85}
.foot svg{width:16px;height:16px}
.chip.open{outline:2px solid var(--acc)}
.x .chip{flex-direction:column;justify-content:center;gap:4px;text-align:center;padding:8px 4px}
.x .chip .t span{font-size:13px;color:var(--soft)}
.cw{position:relative}
.pop{position:absolute;bottom:calc(100% + 8px);z-index:5;min-width:min(240px,100%);display:grid;gap:2px;padding:6px;border-radius:12px;background:var(--bgh-menu,var(--card-background-color,#fff));border:1px solid var(--divider-color,rgba(127,127,127,.35));box-shadow:0 8px 24px rgba(0,0,0,.4)}
.pop.l{left:0}.pop.r{right:0}
.pop button{display:flex;align-items:center;gap:18px;min-height:48px;padding:0 16px;border-radius:8px;font-size:17px;text-align:start;white-space:nowrap}
.pop button svg{color:var(--soft)}
.pop button:hover{background:var(--chip)}
.pop button.sel{background:color-mix(in srgb,var(--acc) 20%,transparent);color:var(--acc)}
.pop button.sel svg{color:var(--acc)}
.warn{color:var(--error-color,#c62828)}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
`;

class BghClimateCard extends HTMLElement {
  constructor() {
    super();
    this._outside = (e) => {
      if (this._menu && !e.composedPath().includes(this)) { this._menu = null; this._render(); }
    };
  }

  setConfig(config) {
    if (!config || !config.entity || !String(config.entity).startsWith("climate.")) {
      throw new Error("Indicá una entidad climate, por ejemplo: entity: climate.aire_living");
    }
    this._cfg = {
      min_temp: 17, max_temp: 30, bar_min: -5, bar_max: 45,
      turbo_preset: "boost", turbo_modes: ["cool"], ...config,
    };
    this._pending = null;
    this._menu = null;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      const r = this.shadowRoot;
      r.addEventListener("click", (e) => this._onClick(e));
      r.addEventListener("pointerdown", (e) => this._drag(e, "down"));
      r.addEventListener("pointermove", (e) => this._drag(e, "move"));
      r.addEventListener("pointerup", (e) => this._drag(e, "up"));
      r.addEventListener("pointercancel", (e) => this._drag(e, "up"));
      r.addEventListener("keydown", (e) => this._onKey(e));
    }
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const st = hass && hass.states[this._cfg.entity];
    const ex = EXTRAS.map((x) => this._cfg[x.key] && hass.states[this._cfg[x.key]]);
    const sig = [st, ...ex, this._cfg.wifi && hass.states[this._cfg.wifi]];
    if (!this._sig || sig.some((v, i) => v !== this._sig[i])) {
      this._sig = sig;
      this._st = st;
      if (this._pending !== null && st && Number(st.attributes.temperature) === this._pending && !this._dragging) {
        this._pending = null;
      }
      if (!this._dragging) this._render();
    }
  }

  getCardSize() { return 10; }

  _wifiFoot() {
    const id = this._cfg.wifi;
    if (!id || !this._hass) return "";
    const ws = this._hass.states[id];
    const pct = ws ? Number(ws.state) : NaN;
    const net = ws && ws.attributes.red;
    if (!ws || !Number.isFinite(pct)) {
      return `<div class="foot" role="status">${svg("mdiWifiOff")}<span>WiFi: sin datos todavía</span></div>`;
    }
    const icon = pct >= 75 ? "mdiWifiStrength4" : pct >= 50 ? "mdiWifiStrength3" : pct >= 25 ? "mdiWifiStrength2" : pct > 0 ? "mdiWifiStrength1" : "mdiWifiStrengthOutline";
    const when = ws.attributes.ultima_busqueda ? ` title="Medido: ${esc(new Date(ws.attributes.ultima_busqueda).toLocaleString())}"` : "";
    return `<div class="foot" role="status" aria-label="Red WiFi ${esc(net || "")}, señal ${pct} %"${when}>${svg(icon)}<span>${esc(net || "WiFi")} · ${pct} %</span></div>`;
  }

  static getStubConfig(hass) {
    // Prefiere un aire de BGH Local y completa Eco, Sleep y Display del mismo dispositivo.
    const reg = hass.entities || {};
    const ids = Object.keys(hass.states);
    const ent = ids.find((e) => e.startsWith("climate.") && reg[e] && reg[e].platform === "bgh_local")
      || ids.find((e) => e.startsWith("climate.")) || "climate.aire_bgh";
    const cfg = { entity: ent };
    const dev = reg[ent] && reg[ent].device_id;
    if (dev) {
      const mine = ids.filter((e) => e.startsWith("binary_sensor.") && reg[e] && reg[e].device_id === dev);
      for (const [key, suf] of [["eco", "_eco"], ["sleep", "_sleep"], ["led", "_display"]]) {
        const hit = mine.find((e) => e.endsWith(suf));
        if (hit) cfg[key] = hit;
      }
      const wifi = ids.find((e) => e.startsWith("sensor.") && reg[e] && reg[e].device_id === dev
        && hass.states[e] && hass.states[e].attributes && "red" in hass.states[e].attributes);
      if (wifi) cfg.wifi = wifi;
    }
    return cfg;
  }

  _call(domain, service, data) {
    return this._hass.callService(domain, service, data);
  }
  _climate(service, data = {}) {
    return this._call("climate", service, { entity_id: this._cfg.entity, ...data });
  }

  _range() {
    const a = this._st.attributes;
    const step = Number(a.target_temp_step) || 1;
    return { lo: Number(this._cfg.min_temp), hi: Number(this._cfg.max_temp), step };
  }

  _setTemp(t, now) {
    const { lo, hi, step } = this._range();
    const next = clamp(Math.round(t / step) * step, lo, hi);
    this._pending = Math.round(next * 10) / 10;
    this._paintDial();
    clearTimeout(this._timer);
    this._timer = setTimeout(() => this._climate("set_temperature", { temperature: this._pending }), now ? 0 : 900);
  }

  connectedCallback() { document.addEventListener("pointerdown", this._outside, true); }
  disconnectedCallback() { document.removeEventListener("pointerdown", this._outside, true); }

  _onKey(e) {
    if (e.key === "Escape" && this._menu) { this._menu = null; this._render(); return; }
    if (!e.target.classList || !e.target.classList.contains("dial") || !this._st) return;
    const d = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[e.key];
    if (!d) return;
    e.preventDefault();
    const { step } = this._range();
    this._setTemp((this._pending ?? Number(this._st.attributes.temperature)) + d * step);
  }

  _angleTemp(e, dial) {
    const r = dial.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * 200 - CX, y = ((e.clientY - r.top) / r.height) * 200 - CY;
    let ang = (Math.atan2(x, -y) * 180) / Math.PI;
    if (ang > A1 || ang < A0) ang = Math.abs(ang - A1) < Math.abs(ang - A0) ? A1 : A0;
    const { lo, hi } = this._range();
    return { d: Math.hypot(x, y), t: lo + ((ang - A0) / (A1 - A0)) * (hi - lo) };
  }

  _drag(e, phase) {
    const dial = this.shadowRoot.querySelector(".dial");
    if (!dial || !this._st || this._st.state === "off") return;
    if (phase === "down") {
      if (!e.composedPath().includes(dial)) return;
      if (Math.abs(this._angleTemp(e, dial).d - R) > 26) return; // solo sobre el arco
      this._dragging = true;
      dial.setPointerCapture(e.pointerId);
    }
    if (!this._dragging) return;
    const { t } = this._angleTemp(e, dial);
    if (phase === "up") {
      this._dragging = false;
      this._setTemp(t, true);
    } else {
      const { lo, hi, step } = this._range();
      this._pending = clamp(Math.round(t / step) * step, lo, hi);
      this._paintDial();
    }
  }

  _onClick(e) {
    const b = e.target.closest("button[data-a]");
    if (!b && this._menu && !e.target.closest(".pop")) { this._menu = null; this._render(); return; }
    if (!b || !this._hass || !this._st) return;
    const a = this._st.attributes, v = b.dataset.v;
    switch (b.dataset.a) {
      case "power":
        this._climate(this._st.state === "off" ? "turn_on" : "turn_off");
        break;
      case "menu":
        this._menu = this._menu === v ? null : v;
        this._render();
        break;
      case "mode":
        this._menu = null;
        this._climate("set_hvac_mode", { hvac_mode: v });
        this._render();
        break;
      case "fan":
        this._menu = null;
        this._climate("set_fan_mode", { fan_mode: v });
        this._render();
        break;
      case "step": {
        const { step } = this._range();
        this._setTemp((this._pending ?? Number(a.temperature)) + Number(v) * step);
        break;
      }
      case "swing": {
        const on = (a.swing_modes || []).find((m) => m !== "off") || "on";
        this._climate("set_swing_mode", { swing_mode: a.swing_mode && a.swing_mode !== "off" ? "off" : on });
        break;
      }
      case "turbo":
        this._climate("set_preset_mode", {
          preset_mode: a.preset_mode === this._cfg.turbo_preset
            ? (a.preset_modes || []).find((p) => p !== this._cfg.turbo_preset) || "none"
            : this._cfg.turbo_preset,
        });
        break;
      case "extra": {
        const id = this._cfg[v];
        const dom = id.split(".")[0];
        if (dom === "button" || dom === "input_button") this._call(dom, "press", { entity_id: id });
        else if (dom === "script") this._call("script", "turn_on", { entity_id: id });
        else this._call("homeassistant", "toggle", { entity_id: id });
        break;
      }
    }
  }

  _bar(cur) {
    const { bar_min: lo, bar_max: hi } = this._cfg;
    const pct = (t) => ((t - lo) / (hi - lo)) * 100;
    const stops = BAR_STOPS.filter(([t]) => t >= lo && t <= hi).map(([t, c]) => `${c} ${pct(t).toFixed(1)}%`).join(",");
    const ticks = [];
    for (let t = Math.ceil(lo / 5) * 5; t <= hi; t += 5) ticks.push(t);
    const p = num(cur) ? clamp(pct(Number(cur)), 0, 100) : null;
    return `<div class="bar" role="img" aria-label="Temperatura actual ${fmt(cur)} °C, escala de ${lo} a ${hi} °C">
      <div class="track" style="background:linear-gradient(90deg,${stops})"></div>
      ${p === null ? "" : `<div class="mark" style="left:${p}%"><span class="tip">${fmt(cur)}°</span></div>`}
      <div class="ticks">${ticks.map((t) => `<span style="left:${pct(t)}%">${t}</span>`).join("")}</div>
    </div>`;
  }

  _dialSvg() {
    const N = 54, seg = [];
    for (let i = 0; i < N; i++) {
      const a = A0 + ((A1 - A0) * i) / N, b = A0 + ((A1 - A0) * (i + 1)) / N + 0.6;
      seg.push(`<path d="${arcPath(a, Math.min(b, A1))}" stroke="${arcColor((i + 0.5) / N)}"/>`);
    }
    const [sx, sy] = pt(A0), [ex, ey] = pt(A1);
    return `<svg class="dial" viewBox="0 0 200 200" tabindex="0" role="slider" aria-label="Temperatura objetivo">
      <g class="seg" fill="none" stroke-width="13">${seg.join("")}
        <circle cx="${sx}" cy="${sy}" r="6.5" fill="${arcColor(0)}" stroke="none"/>
        <circle cx="${ex}" cy="${ey}" r="6.5" fill="${arcColor(1)}" stroke="none"/>
      </g>
      <circle class="cur" r="3.2" fill="#1b1b1b" stroke="#fff" stroke-width="1.6"/>
      <circle class="knob" r="9.5" fill="#fff" stroke-width="3.5" style="filter:drop-shadow(0 1px 2px rgba(0,0,0,.45))"/>
    </svg>`;
  }

  _paintDial() {
    const r = this.shadowRoot, st = this._st;
    if (!r || !st) return;
    const dial = r.querySelector(".dial");
    if (!dial) return;
    const a = st.attributes, { lo, hi } = this._range();
    const t = this._pending ?? Number(a.temperature);
    const off = st.state === "off" || !num(t);
    const knob = dial.querySelector(".knob"), cur = dial.querySelector(".cur");
    const f = clamp((t - lo) / (hi - lo), 0, 1);
    const [kx, ky] = pt(A0 + f * (A1 - A0));
    knob.setAttribute("cx", kx); knob.setAttribute("cy", ky);
    knob.setAttribute("stroke", arcColor(f));
    knob.style.display = off ? "none" : "";
    const c = Number(a.current_temperature);
    if (num(a.current_temperature) && c >= lo && c <= hi) {
      const [cx, cy] = pt(A0 + ((c - lo) / (hi - lo)) * (A1 - A0));
      cur.setAttribute("cx", cx); cur.setAttribute("cy", cy); cur.style.display = "";
    } else cur.style.display = "none";
    dial.setAttribute("aria-valuemin", lo); dial.setAttribute("aria-valuemax", hi);
    dial.setAttribute("aria-valuenow", num(t) ? t : lo);
    dial.setAttribute("aria-valuetext", off ? "Apagado" : `${fmt(t)} grados`);
    const sp = r.querySelector(".setp");
    if (sp) sp.innerHTML = off ? "–" : `${fmt(t)}<sup>°C</sup>`;
    const up = r.querySelector('[data-a="step"][data-v="1"]'), dn = r.querySelector('[data-a="step"][data-v="-1"]');
    if (up) up.disabled = off || t >= hi;
    if (dn) dn.disabled = off || t <= lo;
  }

  _render() {
    if (!this.shadowRoot || !this._cfg) return;
    const st = this._st;
    if (!st) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="card"><p class="warn">No encuentro la entidad ${esc(this._cfg.entity)}.</p></div>`;
      return;
    }
    const a = st.attributes, mode = st.state, isOff = mode === "off";
    const name = this._cfg.name || a.friendly_name || this._cfg.entity;
    const modes = (a.hvac_modes || []).filter((m) => MODES[m]);
    const fans = a.fan_modes || [];
    const fanCur = FANS[a.fan_mode] || { label: a.fan_mode || "–", icon: "mdiFan" };
    const hasSwing = Array.isArray(a.swing_modes) && a.swing_modes.length > 1;
    const swingOn = !!a.swing_mode && a.swing_mode !== "off";
    const hasTurbo = (a.preset_modes || []).includes(this._cfg.turbo_preset);
    const turboOk = hasTurbo && this._cfg.turbo_modes.includes(mode);
    const turboOn = a.preset_mode === this._cfg.turbo_preset;

    const xchip = (act, val, on, icon, label, state, disabled = false, toggle = true) =>
      `<button class="chip${on ? " on" : ""}" data-a="${act}" data-v="${esc(val)}" ${toggle ? `aria-pressed="${on}"` : ""} ${disabled ? "disabled" : ""}>${svg(icon)}<span class="t"><b>${esc(label)}</b><span>${esc(state)}</span></span></button>`;
    const extras = [];
    if (hasSwing) extras.push(xchip("swing", "", swingOn, "mdiArrowOscillating", "Swing", swingOn ? "Encendido" : "Apagado", isOff));
    if (hasTurbo) extras.push(xchip("turbo", "", turboOn && turboOk, "mdiFanPlus", "Turbo", turboOk ? (turboOn ? "Encendido" : "Apagado") : "Solo en frío", isOff || !turboOk));
    for (const x of EXTRAS) {
      const id = this._cfg[x.key];
      if (!id) continue;
      const es = this._hass && this._hass.states[id];
      const isBtn = /^(button|input_button|script)\./.test(id);
      const ro = /^(binary_sensor|sensor)\./.test(id);   // solo lectura: muestra el estado
      const on = !isBtn && !!es && es.state === "on";
      const state = !es ? "No disponible" : isBtn ? "Un paso" : on ? "Encendido" : "Apagado";
      if (ro) extras.push(`<div class="chip ro${on ? " on" : ""}" role="status" title="Se cambia con el control remoto">${svg(x.icon)}<span class="t"><b>${esc(x.label)}</b><span>${esc(state)}</span></span></div>`);
      else extras.push(xchip("extra", x.key, on, x.icon, x.label, state, !es || isOff, !isBtn));
    }

    const item = (act, v, sel, icon, label) =>
      `<button class="${sel ? "sel" : ""}" role="menuitemradio" aria-checked="${sel}" data-a="${act}" data-v="${esc(v)}">${svg(icon)}${esc(label)}</button>`;
    let menu = "";
    if (this._menu === "mode") {
      const ordered = [...modes.filter((m) => m !== "off"), ...modes.filter((m) => m === "off")];
      menu = `<div class="pop l" role="menu" aria-label="Elegir modo">${ordered.map((m) =>
        item("mode", m, m === mode, MODES[m].icon, MODES[m].label)).join("")}</div>`;
    } else if (this._menu === "fan") {
      menu = `<div class="pop r" role="menu" aria-label="Elegir ventilador">${fans.map((f) => {
        const d = FANS[f] || { label: f, icon: "mdiFan" };
        return item("fan", f, f === a.fan_mode, d.icon, d.label);
      }).join("")}</div>`;
    }

    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
<div class="card${isOff ? " off" : ""}">
  <div class="head">
    <div class="name">${esc(name)}</div>
    <button class="pwr${isOff ? "" : " on"}" data-a="power" aria-label="${isOff ? "Encender" : "Apagar"}" aria-pressed="${!isOff}">${svg("mdiPower")}</button>
  </div>
  <div class="now"><div class="lbl">Temperatura actual</div><div class="big">${fmt(a.current_temperature)} °C</div></div>
  ${this._bar(a.current_temperature)}
  <div class="dialwrap">
    ${this._dialSvg()}
    <div class="mid"><div class="mode">${esc((MODES[mode] || { label: mode }).label)}</div><div class="setp"></div></div>
  </div>
  <div class="pm">
    <button data-a="step" data-v="-1" aria-label="Bajar temperatura">${svg("mdiMinus")}</button>
    <button data-a="step" data-v="1" aria-label="Subir temperatura">${svg("mdiPlus")}</button>
  </div>
  <div class="cw">${menu}<div class="chips">
    ${modes.length ? `<button class="chip${this._menu === "mode" ? " open" : ""}" data-a="menu" data-v="mode" aria-expanded="${this._menu === "mode"}">${svg((MODES[mode] || MODES.off).icon)}<span class="t"><b>Modo</b><span>${esc((MODES[mode] || { label: mode }).label)}</span></span></button>` : ""}
    ${fans.length ? `<button class="chip${this._menu === "fan" ? " open" : ""}" data-a="menu" data-v="fan" aria-expanded="${this._menu === "fan"}" ${isOff ? "disabled" : ""}>${svg(fanCur.icon)}<span class="t"><b>Ventilador</b><span>${esc(fanCur.label)}</span></span></button>` : ""}
  </div></div>
  ${extras.length ? `<div class="chips x">${extras.join("")}</div>` : ""}
  ${this._wifiFoot()}
</div>`;
    this._paintDial();
  }
}

if (!customElements.get("bgh-climate-card")) {
  customElements.define("bgh-climate-card", BghClimateCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "bgh-climate-card",
    name: "Aire BGH",
    preview: true,
    description: "Termostato con arco de colores, barra de temperatura y funciones del aire BGH.",
  });
  console.info(`%c BGH-CLIMATE-CARD %c ${VERSION} `, "background:#1e88e5;color:#fff", "");
}

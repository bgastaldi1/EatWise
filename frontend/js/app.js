/*
 Lógica de la página principal con Vue.js.
 Se encarga de cargar los datos del usuario desde localStorage,
 gestionar la búsqueda de alimentos y renderizar de manera
 reactiva los resultados y el gráfico de macros mediante Chart.js libreria que tiene
 funciones por medio de js que vimos muy util para los graficos que queremos hacer
 */

let chart;

const appEatWise = Vue.createApp({
  data() {
    return {
      user: null,
      alimento: '',
      cantidad: '',
      resultado: '',
      feedback: '',
      showGrafico: false,
      panelPremium: false,
      upgradeGratis: false
    };
  },
  computed: {
    // Devuelve la cadena con los detalles del usuario para la cabecera
    detalles() {
      if (!this.user) return '';
      const plan = (String(this.user.planpremium).toLowerCase().includes('premium') || String(this.user.planpremium) === '1' || this.user.planpremium === true)
        ? 'Premium' : 'Gratis';
      return `Objetivo: ${this.user.objetivo} • Restricción: ${this.user.restricciones || '—'} • Plan: ${plan}`;
    }
  },
  methods: {
    analizar() {
      // Validaciones mínimas
      if (!this.alimento || !this.cantidad) {
        this.resultado = 'Completa el alimento y la cantidad.';
        this.feedback = '';
        this.showGrafico = false;
        return;
      }

      // Se cambia usuario_id por usuario
      const url = `${API_URL}/nutricion?q=${encodeURIComponent(this.alimento)}&cantidad=${this.cantidad}&usuario=${this.user.usuario}`;

      fetch(url)
        .then(r => r.json().then(d => {
          if (!r.ok) {
            this.resultado = d.error || 'Error al procesar la solicitud.';
            this.feedback = '';
            this.showGrafico = false;
            return;
          }

          this.resultado = `<b>${d.alimento}</b> (${d.cantidad_g} g)<br>` +
            `Proteínas: ${d.macros.proteina} g • Carbohidratos: ${d.macros.carbohidratos} g • Grasas: ${d.macros.grasas} g<br>` +
            `${d.apto ? '✅ Apto' : '⚠️ No apto'}${d.motivo ? ' - ' + d.motivo : ''}`;

          this.feedback = d.feedback || '';

          if (d.planpremium === true || d.planpremium === 1 || d.planpremium === '1') {
            this.showGrafico = true;
            this.$nextTick(() => {
              const canvas = document.getElementById('chartMacros');
              if (chart) chart.destroy();
              chart = new Chart(canvas, {
                type: 'pie',
                data: {
                  labels: ['Proteínas', 'Carbohidratos', 'Grasas'],
                  datasets: [{ data: [d.macros.proteina, d.macros.carbohidratos, d.macros.grasas] }]
                },
                options: { responsive: true }
              });
            });
          } else {
            this.showGrafico = false;
          }
        }))
        .catch(() => {
          this.resultado = 'Error al conectar con el servidor.';
          this.feedback = '';
          this.showGrafico = false;
        });
    }
  },
  mounted() {
    // Cargar usuario desde localStorage
    const u = JSON.parse(localStorage.getItem('eatwise_user') || 'null');
    if (!u) {
      window.location = 'registro.html';
      return;
    }
    this.user = u;

    // Determinar si el usuario es premium
    const isPremium = String(u.planpremium).toLowerCase().includes('premium') || String(u.planpremium) === '1' || u.planpremium === true;
    this.panelPremium = isPremium;
    this.upgradeGratis = !isPremium;
  }
});

appEatWise.mount('#appApp');

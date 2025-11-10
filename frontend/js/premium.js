document.addEventListener('DOMContentLoaded', () => {
  const u = JSON.parse(localStorage.getItem('eatwise_user') || 'null');
  if (!u) {
    location = 'registro.html';
    return;
  }

  let isPremium = false;
  const plan = String(u.planpremium).toLowerCase().trim();
  if (['1', 'true', 'si', 'sí', 'premium'].includes(plan)) {
    isPremium = true;
  }

  if (!isPremium) {
    datos.textContent = '⚠️ Esta sección es exclusiva para usuarios Premium.';
    return;
  }

  fetch(API_URL + '/premium/metricas?usuario=' + encodeURIComponent(u.usuario))
    .then(r => r.json().then(d => {
      if (!r.ok) {
        datos.textContent = d.error;
        return;
      }

      datos.innerHTML =
        `Peso: ${d.peso} kg • Altura: ${d.altura} cm<br>
         IMC: ${d.imc} (${d.categoria})<br>
         Grasa corporal: ${d.grasa_corporal}% • Masa magra: ${d.masa_magra} kg`;

      consejo.textContent = d.consejo;

      // Mostrar plan de comidas y restaurante recomendado, funcion del panel premium aparte del segmento de composicion corporal
      if (d.plan_dia) {
        const planDiv = document.getElementById("planComidas");
        const p = d.plan_dia;
        let html = `<h3>${p.titulo}</h3>`;

        p.comidas.forEach(c => {
          html += `
            <p> <br> <b>${c.tipo}:</b> ${c.detalle}</p>
            <p class="macros">${c.kcal} kcal – ${c.prote} g proteína • ${c.carbo} g carbohidratos • ${c.grasa} g grasas</p>
          <hr>`;
        });

        html += `
          <p> <br> <b>${p.recomendacion.texto}</b><br>
            <a href="${p.recomendacion.url}" target="_blank">${p.recomendacion.nombre} </a>
          </p>
        `;
        planDiv.innerHTML = html;
      }


      const silueta = document.getElementById('silueta'); //que de una silueta en especifico dependiendo de en que estado fisico se encuentre el usuario
      if (d.categoria.includes('Bajo')) {
        silueta.src = 'img/silueta_delgada.png';
        silueta.style.filter = 'brightness(1.1)';
      } else if (d.categoria.includes('Sobre') || d.categoria.includes('Obesidad')) {
        silueta.src = 'img/silueta_sobrepeso.png';
        silueta.style.filter = 'saturate(0.8)';
      } else {
        silueta.src = 'img/silueta_fit.png';
        silueta.style.filter = 'none';
      }

      const ctx = document.getElementById('chartComposicion').getContext('2d');
      new Chart(ctx, {
        type: 'doughnut',
        data: {
          labels: ['Masa Magra', 'Grasa Corporal'],
          datasets: [{
            data: [d.masa_magra, (d.peso - d.masa_magra)],
            backgroundColor: ['#4caf50', '#ff5252']
          }]
        },
        options: {
          plugins: { legend: { position: 'bottom' } }
        }
      });
    }))
    .catch(err => {
      datos.textContent = 'Error al conectar con el servidor.';
      console.error(err);
    });
});

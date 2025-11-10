//Creamos app de registro de usuarios de forma asincrónica con el uso de vue y js
const app = Vue.createApp({
  data() {
    return {
      usuario: {
        usuario: "",
        password: "",
        nombre: "",
        objetivo: "",
        restricciones: "",
        peso: "",
        altura: "",
        planpremium: ""
      },
      mensaje: "",
      loginUsuario: "",
      loginPassword: "",
      mensajeLogin: "",
      verPassword: false,
      verPasswordLogin: false,
      mostrarRegistro: false
    };
  },

  methods: {
    // Mostrar u ocultar el registro
    toggleRegistro() {
      this.mostrarRegistro = !this.mostrarRegistro;
    },

    // Registrar usuario
    async registrar() {
      if (!this.usuario.usuario || !this.usuario.password) {
        this.mensaje = "Completá usuario y contraseña.";
        return;
      }

      try {
        // Clonamos los datos y normalizamos el plan
        const payload = { ...this.usuario };
        payload.planpremium = String(this.usuario.planpremium).toLowerCase().includes("premium") ? 1 : 0;

        const res = await fetch(API_URL + "/usuarios", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        const data = await res.json();

        if (res.ok) {
          localStorage.setItem("eatwise_user", JSON.stringify(payload));
          window.location = "app.html";
        } else {
          this.mensaje = data.error || "Error al crear el usuario.";
        }
      } catch {
        this.mensaje = "Error de conexión.";
      }
    },

    // Iniciar sesión
    async iniciarSesion() {
      if (!this.loginUsuario || !this.loginPassword) {
        this.mensajeLogin = "Completá los campos.";
        return;
      }

      try {
        const res = await fetch(API_URL + "/usuarios/" + this.loginUsuario);
        const data = await res.json();

        if (!res.ok) {
          this.mensajeLogin = "Usuario no encontrado.";
          return;
        }

        if (data.password === this.loginPassword) {
          localStorage.setItem("eatwise_user", JSON.stringify(data));
          window.location = "app.html";
        } else {
          this.mensajeLogin = "Contraseña incorrecta.";
        }
      } catch {
        this.mensajeLogin = "Error de conexión.";
      }
    }
  }
});

app.mount("#registroApp");

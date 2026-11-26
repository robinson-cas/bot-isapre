# Pendientes de desarrollo — Bot Isapre

1. **Cargas del paciente**: agregar al registro del paciente los datos de cargas (nombre, edad, parentesco). El captador los informa del FUN. El bot debe saber quiénes son cargas para orientar con seguridad.
2. **Base de prestadores con dirección**: pestaña "Prestadores" con código_plan, nombre, tipo, dirección, comuna, teléfono. Se arma una vez por plan.
3. **Cercanía por dirección**: definir si se precalcula al registrar al paciente o se usa API de Google Maps en tiempo real.
4. **Valor de la UF del día**: el bot necesita consumir el valor de la UF actualizado para convertir montos a pesos.
5. **Beneficio farmacia (BC 791)**: agregar campo `beneficio_farmacia: sí/no` a la pestaña Pacientes. Lo informa el captador si vino con el plan; si el paciente lo contrató después, el bot lo consulta o le dice dónde verificar (clientes.consalud.cl o 600 500 9000).
6. **Vademécum de farmacia**: el bot no necesita la lista de medicamentos. Orienta al paciente a verificar en Salcobrand directamente o en consalud.cl.

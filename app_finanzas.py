from flask import Flask, render_template, request
import pandas as pd
import numpy as np
import plotly.express as px

app = Flask(__name__)

def a_float(valor, default=0.0):
    try:
        return float(valor) if valor and valor.strip() != "" else default
    except ValueError:
        return default

def convertir_a_mensual(monto, frecuencia):
    factores = {
        "diario": 30.0,
        "semanal": 4.33,
        "quincenal": 2.0,
        "mensual": 1.0,
        "ninguno": 0.0
    }
    return monto * factores.get(frecuencia, 1.0)

@app.route("/")
def inicio():
    df = pd.read_csv("negocios.csv")
    datos = df.to_dict(orient="records")
    return render_template("index.html", negocios=datos)

@app.route("/evaluar", methods=["POST"])
def evaluar():
    cliente = request.form.get("Nombre_de_Cliente", "Sin nombre")
    negocio = request.form.get("Nombre_de_Negocio", "Sin nombre")
    giro = request.form.get("giro_seleccionado", "").strip().lower()

    ingresos_mes = 0.0
    costos_mes = 0.0
    gastos_mes = 0.0
    alerta = None

    if giro == "comercio":
        
        compras = [a_float(x) for x in request.form.getlist("com_prod_compra")]
        ventas = [a_float(x) for x in request.form.getlist("com_prod_venta")]
        
        porcentajes_costo = []
        for c, v in zip(compras, ventas):
            if v > 0:
                porcentajes_costo.append(c / v)
        
        ratio_costo = np.mean(porcentajes_costo) if len(porcentajes_costo) > 0 else 0.70

        dias_abiertos = len(request.form.getlist("com_dias"))
        d_bueno = a_float(request.form.get("com_dia_bueno"))
        d_regular = a_float(request.form.get("com_dia_regular"))
        d_malo = a_float(request.form.get("com_dia_malo"))

        promedio_diario = np.average([d_bueno, d_regular, d_malo], weights=[1, 3, 1])
        ingresos_mes = promedio_diario * dias_abiertos * 4.33

        merma_pct = a_float(request.form.get("com_merma")) / 100.0
        costos_mes = ingresos_mes * (ratio_costo + merma_pct)

        montos_g = [a_float(x) for x in request.form.getlist("com_gasto_monto")]
        frecs_g = request.form.getlist("com_gasto_frec")
        gastos_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

        surt_grande = convertir_a_mensual(a_float(request.form.get("com_surtido_grande")), request.form.get("com_surtido_grande_frec"))
        surt_chico = convertir_a_mensual(a_float(request.form.get("com_surtido_chico")), request.form.get("com_surtido_chico_frec"))
        surtido_total_mes = surt_grande + surt_chico

        if surtido_total_mes > ingresos_mes and ingresos_mes > 0:
            alerta = f"El cliente reporta surtir ${surtido_total_mes:,.2f} al mes, lo cual es MAYOR a sus ventas declaradas (${ingresos_mes:,.2f}). Posible subdeclaración de ventas o sobreinventario."

    elif giro == "servicio":
        dias_abiertos = len(request.form.getlist("serv_dias"))
        d_bueno = a_float(request.form.get("serv_dia_bueno"))
        d_regular = a_float(request.form.get("serv_dia_regular"))
        d_malo = a_float(request.form.get("serv_dia_malo"))

        promedio_diario = np.average([d_bueno, d_regular, d_malo], weights=[1, 3, 1])
        ingresos_mes = promedio_diario * dias_abiertos * 4.33

        surt_frec = request.form.get("serv_surtido_frec", "ninguno")
        surt_monto = a_float(request.form.get("serv_surtido_monto"))
        costos_mes = convertir_a_mensual(surt_monto, surt_frec)

        montos_g = [a_float(x) for x in request.form.getlist("serv_gasto_monto")]
        frecs_g = request.form.getlist("serv_gasto_frec")
        gastos_op = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))
        
        pago_equipo = convertir_a_mensual(a_float(request.form.get("serv_equipo_pago")), request.form.get("serv_equipo_frec"))
        gastos_mes = gastos_op + pago_equipo

    elif giro in ["produccion", "productor"]:
        meses_ciclo = a_float(request.form.get("prod_meses_ciclo"), default=1.0)
        if meses_ciclo <= 0:
            meses_ciclo = 1.0

        insumos = [a_float(x) for x in request.form.getlist("prod_insumo_costo")]
        costo_ciclo = sum(insumos)
        costos_mes = costo_ciclo / meses_ciclo

        v_alto = a_float(request.form.get("prod_vol_alto"))
        v_medio = a_float(request.form.get("prod_vol_medio"))
        v_bajo = a_float(request.form.get("prod_vol_bajo"))

        meses_lista = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        ingresos_anuales_lotes = []
        for m in meses_lista:
            temp = request.form.get(f"prod_temp_{m}", "media")
            if temp == "alta":
                ingresos_anuales_lotes.append(v_alto)
            elif temp == "poca":
                ingresos_anuales_lotes.append(v_bajo)
            else:
                ingresos_anuales_lotes.append(v_medio)

        ingreso_promedio_lote = np.mean(ingresos_anuales_lotes)
        ingresos_mes = ingreso_promedio_lote / meses_ciclo

        montos_g = [a_float(x) for x in request.form.getlist("prod_gasto_monto")]
        frecs_g = request.form.getlist("prod_gasto_frec")
        gastos_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

    utilidad_bruta = ingresos_mes - costos_mes
    ganancia_neta = utilidad_bruta - gastos_mes

    df_grafica = pd.DataFrame({
        "Concepto": ["Ingresos Brutos", "Costos Directos", "Gastos Operativos", "Ganancia Neta"],
        "Monto ($)": [ingresos_mes, costos_mes, gastos_mes, ganancia_neta]
    })

    fig = px.bar(
        df_grafica,
        x="Concepto",
        y="Monto ($)",
        color="Concepto",
        title=f"Distribución Financiera Mensual - {negocio}",
        text_auto=".2s"
    )
    grafica_html = fig.to_html(full_html=False)

    datos_resultado = {
        "cliente": cliente,
        "negocio": negocio,
        "giro": giro,
        "ingresos_mes": ingresos_mes,
        "costos_mes": costos_mes,
        "utilidad_bruta": utilidad_bruta,
        "gastos_mes": gastos_mes,
        "ganancia_neta": ganancia_neta,
        "alerta": alerta
    }

    return render_template("resultado.html", datos=datos_resultado, grafica_html=grafica_html)

if __name__ == "__main__":
    app.run(debug=True)
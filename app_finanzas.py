from flask import Flask, render_template, request, session
import pandas as pd
import numpy as np
import plotly.express as px

app = Flask(__name__)
app.secret_key = "clave_secreta_un_respiro"

def a_float(valor, default=0.0):
    try:
        return float(valor) if valor and str(valor).strip() != "" else default
    except ValueError:
        return default

def a_lista(diccionario, clave):
    val = diccionario.get(clave, [])
    if isinstance(val, list):
        return val
    elif val == "":
        return []
    return [val]

def convertir_a_mensual(monto, frecuencia):
    factores = {
        "diario": 30.0,
        "semanal": 4.33,
        "quincenal": 2.0,
        "mensual": 1.0,
        "bimestral": 0.5,
        "ninguno": 0.0
    }
    return monto * factores.get(frecuencia, 1.0)

def obtener_negocios():
    sheet_id = "1x8ezG6dD-jHJdNYuzVDBzFrKLlpOjFmggPjgFpTf1V0"
    gid = "1035196503"
    dominio = "https://docs.google.com"
    ruta = f"/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    url = dominio + ruta
    
    try:
        df = pd.read_csv(url)
        df.columns = df.columns.str.strip()
        return df.to_dict(orient="records")
    except Exception as e:
        print(f"Error al leer Google Sheets: {e}")
        return [
            {"el negocio": "Tienda de abarrotes", "el giro": "comercio"},
            {"el negocio": "Estética / Barbería", "el giro": "servicio"},
            {"el negocio": "Panadería / Repostería", "el giro": "produccion"}
        ]

@app.route("/")
def inicio():
    return render_template("index.html")

@app.route("/evaluacion/<nivel>")
def mostrar_evaluacion(nivel):
    datos = obtener_negocios()
    if nivel == "nuevo":
        return render_template("form_nuevo.html", negocios=datos, nivel="Nuevo negocio")
    elif nivel == "establecido":
        return render_template("form_establecido.html", negocios=datos, nivel="Local establecido")
    elif nivel == "microempresa":
        return render_template("form_microempresa.html", negocios=datos, nivel="Microempresa")
    else:
        return render_template("index.html")

@app.route("/paso2", methods=["POST"])
def paso2():
    datos_paso1 = {}
    for clave in request.form:
        lista = request.form.getlist(clave)
        datos_paso1[clave] = lista if len(lista) > 1 else lista[0]
        
    session["paso1"] = datos_paso1
    return render_template("paso2_personal.html")

@app.route("/evaluar", methods=["POST"])
def evaluar():
    p1 = session.get("paso1", {})
    
    negocio = p1.get("Nombre_de_Negocio", "Sin nombre")
    tipo_negocio = p1.get("Tipo_de_negocio", "No especificado")
    nivel = p1.get("nivel_negocio", "nuevo").strip().lower()
    giro = p1.get("giro_seleccionado", "").strip().lower()

    ingresos_mes = 0.0
    costos_mes = 0.0
    gastos_negocio_mes = 0.0
    alertas = []

    if nivel == "nuevo":
        if giro == "comercio":
            compras = [a_float(x) for x in a_lista(p1, "com_prod_compra")]
            ventas = [a_float(x) for x in a_lista(p1, "com_prod_venta")]
            ratios = [c / v for c, v in zip(compras, ventas) if v > 0]
            ratio_costo = np.mean(ratios) if len(ratios) > 0 else 0.70

            dias = len(a_lista(p1, "com_dias"))
            d_bueno = a_float(p1.get("com_dia_bueno"))
            d_reg = a_float(p1.get("com_dia_regular"))
            d_malo = a_float(p1.get("com_dia_malo"))
            prom_diario = np.average([d_bueno, d_reg, d_malo], weights=[1, 3, 1])
            ingresos_mes = prom_diario * dias * 4.33

            surtido = convertir_a_mensual(a_float(p1.get("com_surtido_monto")), p1.get("com_surtido_frec", "semanal"))
            costos_mes = max(ingresos_mes * ratio_costo, surtido)

            if surtido > ingresos_mes and ingresos_mes > 0:
                alertas.append(f"Reportas invertir ${surtido:,.2f}/mes en surtido, pero tus ventas estimadas son de ${ingresos_mes:,.2f}/mes. Revisa tus precios o ventas diarias.")

            montos_g = [a_float(x) for x in a_lista(p1, "com_gasto_monto")]
            frecs_g = a_lista(p1, "com_gasto_frec")
            gastos_negocio_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

        elif giro == "servicio":
            dias = len(a_lista(p1, "serv_dias"))
            d_bueno = a_float(p1.get("serv_dia_bueno"))
            d_reg = a_float(p1.get("serv_dia_regular"))
            d_malo = a_float(p1.get("serv_dia_malo"))
            prom_diario = np.average([d_bueno, d_reg, d_malo], weights=[1, 3, 1])
            ingresos_mes = prom_diario * dias * 4.33

            costos_mes = convertir_a_mensual(a_float(p1.get("serv_surtido_monto")), p1.get("serv_surtido_frec", "ninguno"))

            montos_g = [a_float(x) for x in a_lista(p1, "serv_gasto_monto")]
            frecs_g = a_lista(p1, "serv_gasto_frec")
            gastos_negocio_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

        elif giro in ["produccion", "productor"]:
            insumos = [a_float(x) for x in a_lista(p1, "prod_insumo_costo")]
            costo_tanda = sum(insumos)
            tandas_sem = a_float(p1.get("prod_tandas_semana"))
            venta_tanda = a_float(p1.get("prod_venta_tanda"))

            ingresos_mes = venta_tanda * tandas_sem * 4.33
            costos_mes = costo_tanda * tandas_sem * 4.33

            montos_g = [a_float(x) for x in a_lista(p1, "prod_gasto_monto")]
            frecs_g = a_lista(p1, "prod_gasto_frec")
            gastos_negocio_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

    elif nivel == "establecido":
        if giro == "comercio":
            compras = [a_float(x) for x in a_lista(p1, "com_prod_compra")]
            ventas = [a_float(x) for x in a_lista(p1, "com_prod_venta")]
            ratios = [c / v for c, v in zip(compras, ventas) if v > 0]
            ratio_costo = np.mean(ratios) if len(ratios) > 0 else 0.70

            dias = len(a_lista(p1, "com_dias"))
            d_bueno = a_float(p1.get("com_dia_bueno"))
            d_reg = a_float(p1.get("com_dia_regular"))
            d_malo = a_float(p1.get("com_dia_malo"))
            prom_diario = np.average([d_bueno, d_reg, d_malo], weights=[1, 3, 1])
            ingresos_mes = prom_diario * dias * 4.33

            surt_g = convertir_a_mensual(a_float(p1.get("com_surtido_grande")), p1.get("com_surtido_grande_frec", "semanal"))
            surt_c = convertir_a_mensual(a_float(p1.get("com_surtido_chico")), p1.get("com_surtido_chico_frec", "diario"))
            surtido_total = surt_g + surt_c
            costos_mes = ingresos_mes * ratio_costo

            if surtido_total > ingresos_mes and ingresos_mes > 0:
                alertas.append(f"El surtido mensual (${surtido_total:,.2f}) supera las ventas declaradas (${ingresos_mes:,.2f}). Posible subdeclaración de ventas o sobreinventario.")

            montos_g = [a_float(x) for x in a_lista(p1, "com_gasto_monto")]
            frecs_g = a_lista(p1, "com_gasto_frec")
            gastos_negocio_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

        elif giro == "servicio":
            dias = len(a_lista(p1, "serv_dias"))
            d_bueno = a_float(p1.get("serv_dia_bueno"))
            d_reg = a_float(p1.get("serv_dia_regular"))
            d_malo = a_float(p1.get("serv_dia_malo"))
            prom_diario = np.average([d_bueno, d_reg, d_malo], weights=[1, 3, 1])
            ingresos_mes = prom_diario * dias * 4.33

            costos_mes = convertir_a_mensual(a_float(p1.get("serv_surtido_monto")), p1.get("serv_surtido_frec", "ninguno"))

            montos_g = [a_float(x) for x in a_lista(p1, "serv_gasto_monto")]
            frecs_g = a_lista(p1, "serv_gasto_frec")
            gastos_negocio_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

        elif giro in ["produccion", "productor"]:
            meses_ciclo = a_float(p1.get("prod_meses_ciclo"), default=1.0)
            if meses_ciclo <= 0:
                meses_ciclo = 1.0

            insumos = [a_float(x) for x in a_lista(p1, "prod_insumo_costo")]
            costos_mes = sum(insumos) / meses_ciclo

            v_alto = a_float(p1.get("prod_vol_alto"))
            v_medio = a_float(p1.get("prod_vol_medio"))
            v_bajo = a_float(p1.get("prod_vol_bajo"))
            ingreso_ciclo = np.average([v_alto, v_medio, v_bajo], weights=[1, 3, 1])
            ingresos_mes = ingreso_ciclo / meses_ciclo

            montos_g = [a_float(x) for x in a_lista(p1, "prod_gasto_monto")]
            frecs_g = a_lista(p1, "prod_gasto_frec")
            gastos_negocio_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))

    elif nivel == "microempresa":
        if giro == "comercio":
            ventas_suc = [a_float(x) for x in a_lista(p1, "com_suc_venta")]
            gastos_suc = [a_float(x) for x in a_lista(p1, "com_suc_gasto")]
            ingresos_mes = sum(ventas_suc)
            costos_mes = a_float(p1.get("com_costo_mercancia_mes"))

            montos_g = [a_float(x) for x in a_lista(p1, "com_gasto_monto")]
            frecs_g = a_lista(p1, "com_gasto_frec")
            gastos_centrales = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))
            gastos_negocio_mes = sum(gastos_suc) + gastos_centrales

        elif giro == "servicio":
            ventas_suc = [a_float(x) for x in a_lista(p1, "serv_suc_venta")]
            gastos_suc = [a_float(x) for x in a_lista(p1, "serv_suc_gasto")]
            ingresos_mes = sum(ventas_suc)
            costos_mes = a_float(p1.get("serv_costo_insumos_mes"))

            montos_g = [a_float(x) for x in a_lista(p1, "serv_gasto_monto")]
            frecs_g = a_lista(p1, "serv_gasto_frec")
            gastos_centrales = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))
            gastos_negocio_mes = sum(gastos_suc) + gastos_centrales

        elif giro in ["produccion", "productor"]:
            ventas_suc = [a_float(x) for x in a_lista(p1, "prod_suc_venta")]
            gastos_suc = [a_float(x) for x in a_lista(p1, "prod_suc_gasto")]
            ingresos_mes = sum(ventas_suc)
            costos_mes = a_float(p1.get("prod_materia_prima_mes"))

            montos_g = [a_float(x) for x in a_lista(p1, "prod_gasto_monto")]
            frecs_g = a_lista(p1, "prod_gasto_frec")
            gastos_centrales = sum(convertir_a_mensual(m, f) for m, f in zip(montos_g, frecs_g))
            gastos_negocio_mes = sum(gastos_suc) + gastos_centrales

    valor_equipo = a_float(p1.get("valor_equipo"))
    valor_inventario = a_float(p1.get("valor_inventario"))
    cuentas_cobrar = a_float(p1.get("cuentas_por_cobrar"))
    pago_proveedores = a_float(p1.get("pago_proveedores_mes"))

    montos_fam = [a_float(x) for x in request.form.getlist("fam_gasto_monto")]
    frecs_fam = request.form.getlist("fam_gasto_frec")
    gastos_familiares_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_fam, frecs_fam))

    montos_deuda = [a_float(x) for x in request.form.getlist("deuda_monto")]
    frecs_deuda = request.form.getlist("deuda_frec")
    deudas_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_deuda, frecs_deuda)) + pago_proveedores
    ingresos_adicionales = a_float(request.form.get("ingresos_adicionales"))

    montos_fam = [a_float(x) for x in request.form.getlist("fam_gasto_monto")]
    frecs_fam = request.form.getlist("fam_gasto_frec")
    gastos_familiares_mes = sum(convertir_a_mensual(m, f) for m, f zip(montos_fam, frecs_fam))

    montos_deuda = [a_float(x) for x in request.form.getlist("deuda_monto")]
    frecs_deuda = request.form.getlist("deuda_frec")
    deudas_mes = sum(convertir_a_mensual(m, f) for m, f in zip(montos_deuda, frecs_deuda)) + pago_proveedores

    ingresos_adicionales = a_float(p1.get("ingresos_adicionales"))

    utilidad_negocio = ingresos_mes - costos_mes - gastos_negocio_mes
    flujo_libre_real = (utilidad_negocio + ingresos_adicionales) - gastos_familiares_mes - deudas_mes

    if utilidad_negocio <= 0:
        alertas.append("El negocio actualmente no genera utilidad operativa positiva; los costos y gastos del local absorben todas las ventas.")
    elif flujo_libre_real < 0:
        alertas.append(f"El negocio es rentable (${utilidad_negocio:,.2f}/mes), pero tus gastos familiares y deudas actuales superan esa ganancia por ${abs(flujo_libre_real):,.2f}/mes.")

    df_grafica = pd.DataFrame({
        "Concepto": [
            "1. Ingresos Brutos",
            "2. Costos Directos",
            "3. Gastos Negocio",
            "4. Otros Ingresos",
            "5. Gastos Casa",
            "6. Deudas Actuales",
            "6. Flujo Libre Real"
        ],
        "Monto ($)": [
            ingresos_mes,
            costos_mes,
            gastos_negocio_mes,
            ingresos_adicionales,
            gastos_familiares_mes,
            deudas_mes,
            flujo_libre_real
        ]
    })

    fig = px.bar(
        df_grafica,
        x="Concepto",
        y="Monto ($)",
        color="Concepto",
        title=f"Radiografía Financiera Mensual - {negocio}",
        text_auto=".2s",
        color_discrete_sequence=["#5F8D75", "#E0A96D", "#D97B66", "#4A90E2" "#7BB7D6", "#9E7BB5", "#2E5A44"]
    )
    fig.update_layout(showlegend=False, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    grafica_html = fig.to_html(full_html=False)

    datos_resultado = {
        "negocio": negocio,
        "tipo_negocio": tipo_negocio,
        "nivel": nivel.capitalize(),
        "giro": giro.capitalize(),
        "ingresos_mes": ingresos_mes,
        "costos_mes": costos_mes,
        "gastos_negocio_mes": gastos_negocio_mes,
        "utilidad_negocio": utilidad_negocio,
        "ingresos_adicionales": ingresos_adicionales,
        "gastos_familiares_mes": gastos_familiares_mes,
        "deudas_mes": deudas_mes,
        "flujo_libre_real": flujo_libre_real,
        "valor_equipo": valor_equipo,
        "valor_inventario": valor_inventario,
        "cuentas_cobrar": cuentas_cobrar,
        "alertas": alertas
    }

    return render_template("resultado.html", datos=datos_resultado, grafica_html=grafica_html)

if __name__ == "__main__":
    app.run(debug=False)
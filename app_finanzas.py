import pandas as pd
import numpy as np
import plotly.express as px

from flask import Flask, render_template

app = Flask(__name__)

@app.route("/")
def inicio():
    df = pd.read_csv("negocios.csv")
    datos = df.to_dict(orient="records")
    return render_template("index.html", negocios=datos)

if __name__ == "__main__":
    app.run(debug=True)
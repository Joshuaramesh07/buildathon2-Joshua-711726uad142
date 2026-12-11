"""
🟡 MEDIUM · Exercise F2: Square of a number
Task: visiting /square/7 shows "7 × 7 = 49". Any number should work: /square/12 shows 144.

There is NO solution for this one: you write it. The starter code below already runs:
the home page works, but its link gives "404 Not Found" until you finish TODO 1 and 2.

Run it (terminal in the practice/flask/f2_square folder):
    python app.py
Then open http://127.0.0.1:8000 . Save the file and refresh the browser after each TODO.

Stuck? Ask your AI tutor: "I'm on TODO 1 of practice F2. Give me one hint, not the answer."
"""
from flask import Flask

app = Flask(__name__)


@app.route("/")
def home():
    return "<h1>Home Page</h1><p>Try visiting <a href='/square/7'>/square/7</a> or <a href='/cube/3'>/cube/3</a></p>"

# TODO 1, 2, & 3: Route for squaring a number with a link back home
@app.route("/square/<int:n>")
def square(n):
    return f"<h1>{n} × {n} = {n * n}</h1><a href='/'>Home</a>"

# TODO 4: Route for cubing a number
@app.route("/cube/<int:n>")
def cube(n):
    return f"<h1>{n} × {n} × {n} = {n * n * n}</h1><a href='/'>Home</a>"

# TODO 1: add a route for URLs like /square/7
#   Hint: a route with a variable part looks like @app.route("/hello/<name>").
#         Use <int:n> instead of <name>: the int: turns the URL text into a number.

# TODO 2: right below the route, write the function: def square(n):
#   Hint: return an f-string, for example f"<h1>{n} × {n} = ...</h1>"
#         Python multiplies with *

# TODO 3: add a link back to the home page in the square page.
#   Hint: <a href='/'>Home</a>

# TODO 4 (extra): add /cube/<int:n> that shows n × n × n.
#   Then try /square/hello in the browser. What happens, and why?


if __name__ == "__main__":
    app.run(debug=True, port=8000)

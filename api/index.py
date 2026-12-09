app = Flask(__name__)

@app.route('/', methods=['GET', 'POST'])
def webhook():
    if request.method == 'POST':
        try:
            update = request.get_json(force=True)
            if update:
                process_update(update)
        except Exception as e:
            print(e)
        return 'ok'
    return 'Bot is running!'

handler = app

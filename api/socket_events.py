def register_socket_events(socketio):
    @socketio.on("join_job")
    def handle_join(data):
        from flask_socketio import join_room
        job_id = data.get("job_id")
        if job_id:
            join_room(job_id)

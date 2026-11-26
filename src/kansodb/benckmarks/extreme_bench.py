from kansodb.utils.bench_time import medir_tiempo


def exec_benchmarks(db):
    @medir_tiempo
    def testing_set_users():
        for i in range(1000):
            db.set(f"users.user{i}", {"name": f"user_{i}", "age": i})

    @medir_tiempo
    def testing_get_users():
        _stack = []

        for i in range(1000):
            current = db.get(f"users.user{i}")
            _stack.append(current)

    @medir_tiempo
    def testing_update_users():
        for i in range(1000):
            db.update(
                f"users.user{i}",
                {"name": f"user_updated_{i}", "age": i},
            )

    @medir_tiempo
    def testing_find_user():
        for i in range(1000):
            db.set(f"users.user{i}", {"name": f"user_{i}", "age": i})

        db.find("users", {"name_"})

    testing_set_users()
    testing_get_users()
    testing_update_users()

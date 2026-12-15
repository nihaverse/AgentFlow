class IllegalTransition(Exception):
    def __init__(self, state: object, event: object) -> None:
        self.state = state
        self.event = event
        super().__init__(state, event)

    def __str__(self) -> str:
        return f"No legal transition from {self.state.name} on event {self.event.name}"

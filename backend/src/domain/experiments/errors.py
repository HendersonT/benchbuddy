from __future__ import annotations

from uuid import UUID


class ExperimentNotFoundError(Exception):
    def __init__(self, experiment_id: UUID):
        self.experiment_id = experiment_id
        super().__init__(f"Experiment not found: {experiment_id}")


class InvalidExperimentStateError(Exception):
    def __init__(self, experiment_id: UUID, current_status: str, action: str):
        self.experiment_id = experiment_id
        self.current_status = current_status
        self.action = action
        super().__init__(
            f"Cannot {action} on experiment {experiment_id}: "
            f"status is '{current_status}'"
        )


class MaterialNotFoundError(Exception):
    def __init__(self, material_id: UUID):
        self.material_id = material_id
        super().__init__(f"Experiment material not found: {material_id}")

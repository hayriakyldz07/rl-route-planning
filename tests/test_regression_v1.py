"""Phase 2 must not change v1 results: the v1 configs still give bit-identical Q-tables.

The reference tables in tests/data/v1_q_tables were saved with the v1 code, before any
Phase 2 change (Phase 2 spec, "Verification").
"""

import numpy as np
import pytest

from routeplan.train import run_training


@pytest.mark.parametrize("name", ["2x2", "4x4", "8x8"])
def test_v1_configs_reproduce_reference_q_tables(project_root, tmp_path, name):
    result = run_training(project_root / "configs" / f"{name}.yaml", tmp_path / "run")
    reference = np.load(project_root / "tests" / "data" / "v1_q_tables" / f"{name}.npy")
    assert np.array_equal(result.q, reference)

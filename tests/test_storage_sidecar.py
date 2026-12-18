"""Pure-function tests for structured storage sidecar ingestion."""

import copy
import json

import pytest

from storage_sidecar import (
    SCHEMA_VERSION,
    SidecarError,
    load_sidecar,
    normalize_tri_state,
    observation_id,
    observation_to_fact,
    sidecar_summary,
)


IMAGE_SHA = "a" * 64
IMAGE_SIZE = (1200, 900)


def make_observation(**overrides):
    obs = {
        "source": "storage_precheck",
        "check_type": "storage",
        "source_image": "frame.jpg",
        "frame_id": None,
        "zone": {"location": "下层中部", "bbox_xyxy": [120, 300, 520, 610]},
        "subject_instance_ids": ["container-b", "container-a"],
        "chemical_reagent_present": True,
        "co_storage_observed": True,
        "same_storage_zone": True,
        "mixed_storage_observed": True,
        "segregation_visible": False,
        "disordered_accumulation_observed": False,
        "bagged_containers_mixed": True,
        "zone_visibility_sufficient": True,
        "per_container_labels": [{"label_status": "present", "confidence": 0.9}],
        "evidence": "袋装容器与其他容器位于同一层。",
        "uncertainty": "",
        "confidence": 0.86,
        "identity_verified": False,
        "hazard_class": None,
        "inventory_id": None,
    }
    obs.update(overrides)
    obs["observation_id"] = observation_id(
        IMAGE_SHA, obs["zone"], sorted(obs["subject_instance_ids"])
    )
    return obs


def make_sidecar(observations=None, **overrides):
    sidecar = {
        "schema_version": SCHEMA_VERSION,
        "sidecar_id": "ssc_" + IMAGE_SHA[:16],
        "source_image": "frame.jpg",
        "image_sha256": IMAGE_SHA,
        "image_width": IMAGE_SIZE[0],
        "image_height": IMAGE_SIZE[1],
        "produced_by": {"agent": "dedicated_storage_precheck", "run_id": "synthetic-test"},
        "observations": [make_observation()] if observations is None else observations,
    }
    sidecar.update(overrides)
    return sidecar


def to_fact(facts_or_observation, observations=None):
    """Pass the same image context required by the production adapter."""
    return observation_to_fact(
        facts_or_observation,
        observations,
        image_sha256=IMAGE_SHA,
        source_image="frame.jpg",
        image_size=IMAGE_SIZE,
    )


def write_and_load(tmp_path, sidecar, expected_sha=IMAGE_SHA, image_size=IMAGE_SIZE):
    path = tmp_path / "sidecar.json"
    path.write_text(json.dumps(sidecar, ensure_ascii=False), encoding="utf-8")
    return load_sidecar(path, expected_sha, image_size)


def test_valid_sidecar_normalizes_without_mutating_input(tmp_path):
    sidecar = make_sidecar()
    original = copy.deepcopy(sidecar)
    observations = write_and_load(tmp_path, sidecar)
    assert len(observations) == 1
    assert observations[0]["subject_instance_ids"] == ["container-a", "container-b"]
    assert observations[0]["bagged_containers_mixed"] is True
    assert observations[0]["segregation_visible"] is False
    assert observations[0]["per_container_labels"][0]["label_status"] == "present"
    assert sidecar == original


@pytest.mark.parametrize(
    "overrides,match",
    [
        ({"schema_version": "storage-sidecar-v2"}, "schema_version"),
        ({"sidecar_id": "ssc_wrong"}, "sidecar_id"),
        ({"observations": {}}, "observations must be an array"),
        ({"image_width": 0}, "image_width"),
    ],
)
def test_top_level_schema_validation(tmp_path, overrides, match):
    with pytest.raises(SidecarError, match=match):
        write_and_load(tmp_path, make_sidecar(**overrides))


def test_duplicate_observation_id_rejects_whole_sidecar(tmp_path):
    obs = make_observation()
    with pytest.raises(SidecarError, match="duplicate observation_id"):
        write_and_load(tmp_path, make_sidecar([obs, copy.deepcopy(obs)]))


@pytest.mark.parametrize(
    "bbox",
    [
        [-1, 300, 520, 610],
        [120, 300, 1201, 610],
        [120, 300, 520, 901],
        [520, 300, 120, 610],
        [120, 610, 520, 300],
    ],
)
def test_out_of_bounds_or_inverted_bbox_is_rejected(tmp_path, bbox):
    obs = make_observation(zone={"location": "下层", "bbox_xyxy": bbox})
    with pytest.raises(SidecarError, match="bbox_xyxy"):
        write_and_load(tmp_path, make_sidecar([obs]))


def test_image_sha_mismatch_is_rejected(tmp_path):
    with pytest.raises(SidecarError, match="does not match the expected image"):
        write_and_load(tmp_path, make_sidecar(), expected_sha="b" * 64)


def test_image_size_mismatch_is_rejected(tmp_path):
    with pytest.raises(SidecarError, match="dimensions"):
        write_and_load(tmp_path, make_sidecar(), image_size=(640, 480))


@pytest.mark.parametrize("value", [None, "unknown"])
def test_none_and_unknown_remain_unknown(value):
    assert normalize_tri_state(value) == "unknown"


@pytest.mark.parametrize("value", [True, False])
def test_json_booleans_keep_their_identity(value):
    assert normalize_tri_state(value) is value


@pytest.mark.parametrize("value", ["false", "true", "yes", "", 0, 1, [], {}])
def test_text_numbers_and_containers_are_not_coerced_to_bool(value):
    with pytest.raises(SidecarError):
        normalize_tri_state(value)


def test_missing_tri_state_fields_default_to_unknown(tmp_path):
    obs = make_observation()
    del obs["mixed_storage_observed"]
    obs["segregation_visible"] = None
    loaded = write_and_load(tmp_path, make_sidecar([obs]))[0]
    assert loaded["mixed_storage_observed"] == "unknown"
    assert loaded["segregation_visible"] == "unknown"
    assert loaded["mixed_storage_observed"] is not False


def test_observation_id_is_deterministic_and_subject_order_independent():
    zone = {"location": "下层中部", "bbox_xyxy": [120, 300, 520, 610]}
    first = observation_id(IMAGE_SHA, zone, ["container-b", "container-a"])
    second = observation_id(IMAGE_SHA, zone, ["container-a", "container-b"])
    assert first == second
    assert first.startswith("obs_") and len(first) == 20
    changed_zone = {"location": zone["location"], "bbox_xyxy": [121, 300, 520, 610]}
    assert observation_id(IMAGE_SHA, changed_zone, ["container-a", "container-b"]) != first
    assert observation_id("b" * 64, zone, ["container-a", "container-b"]) != first


def test_observation_to_fact_only_adds_storage_observations():
    facts = {
        "source_image": "frame.jpg",
        "items": [{"id": "real-container", "kind": "reagent_container"}],
        "reagent_checks": [{"check_type": "label", "label_status": "missing"}],
    }
    original = copy.deepcopy(facts)
    obs = make_observation(subject_instance_ids=["z", "a"], mixed_storage_observed=None)
    result = to_fact(facts, [obs])
    assert facts == original
    assert result["items"] == facts["items"]
    assert result["reagent_checks"] == facts["reagent_checks"]
    assert set(result) == set(facts) | {"storage_observations"}
    assert result["storage_observations"][0]["subject_instance_ids"] == ["a", "z"]
    assert result["storage_observations"][0]["mixed_storage_observed"] == "unknown"


def test_single_observation_design_form_returns_additive_facts():
    result = to_fact(make_observation())
    assert set(result) == {"storage_observations"}
    assert len(result["storage_observations"]) == 1


def test_existing_storage_observations_are_never_overwritten():
    with pytest.raises(SidecarError, match="refusing to overwrite"):
        to_fact({"storage_observations": [{"observation_id": "keep"}]}, [])


def test_summary_counts_complete_unknown_confirmed_and_rate():
    rows = [
        {"mixed_storage_observed": True},
        {"mixed_storage_observed": False},
        {},
    ]
    stats = sidecar_summary(rows)["mixed_storage_observed"]
    assert stats == {
        "total": 3,
        "complete": 2,
        "unknown": 1,
        "confirmed": 1,
        "complete_rate": pytest.approx(2 / 3),
    }
    assert sidecar_summary([])["mixed_storage_observed"]["complete_rate"] == 0.0


@pytest.mark.parametrize(
    "bagged,disordered",
    [(True, False), (False, True)],
)
def test_positive_bagged_and_dense_observations_keep_independent_fields(bagged, disordered):
    obs = make_observation(
        bagged_containers_mixed=bagged,
        disordered_accumulation_observed=disordered,
    )
    stored = to_fact({}, obs)["storage_observations"][0]
    assert stored["bagged_containers_mixed"] is bagged
    assert stored["disordered_accumulation_observed"] is disordered
    assert stored["zone"]["bbox_xyxy"] == [120, 300, 520, 610]
    assert stored["observation_id"] == obs["observation_id"]


def test_occlusion_unknown_is_not_turned_into_visible_mixing_or_no_segregation():
    obs = make_observation(mixed_storage_observed=None)
    del obs["segregation_visible"]
    stored = to_fact({}, obs)["storage_observations"][0]
    assert stored["mixed_storage_observed"] == "unknown"
    assert stored["segregation_visible"] == "unknown"


def test_non_reagent_area_remains_false_despite_free_text():
    obs = make_observation(
        chemical_reagent_present=False,
        evidence="纸盒、水杯、空玻璃器械和塑料袋；文本提到混放。",
    )
    stored = to_fact({}, obs)["storage_observations"][0]
    assert stored["chemical_reagent_present"] is False
    assert stored["evidence"] == obs["evidence"]


def test_plastic_bag_text_does_not_fill_missing_storage_evidence():
    obs = make_observation(mixed_storage_observed=None, same_storage_zone=None)
    obs["evidence"] = "只见塑料袋，瓶子数量多，存在溢出风险。"
    stored = to_fact({}, obs)["storage_observations"][0]
    assert stored["mixed_storage_observed"] == "unknown"
    assert stored["same_storage_zone"] == "unknown"
    assert "spill_or_obstruction" not in stored


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda obs: obs.pop("observation_id"), "observation_id"),
        (lambda obs: obs.update(observation_id="obs_arbitrary"), "observation_id"),
        (lambda obs: obs.update(source="vlm"), "source"),
        (lambda obs: obs.update(check_type="label"), "check_type"),
        (lambda obs: obs.update(source_image="other.jpg"), "source_image"),
    ],
)
def test_orphan_or_untrusted_observation_is_rejected(tmp_path, mutate, match):
    obs = make_observation()
    mutate(obs)
    with pytest.raises(SidecarError, match=match):
        write_and_load(tmp_path, make_sidecar([obs]))


def test_example_inventory_is_not_connected_to_unverified_observation():
    facts = {
        "inventory": [{"inventory_id": "example-acid", "name": "示例酸", "hazard_class": "acid"}],
        "items": [{"id": "real-visible-container"}],
    }
    original = copy.deepcopy(facts)
    obs = make_observation(
        subject_instance_ids=[],
        identity_verified=False,
        hazard_class=None,
        inventory_id=None,
        evidence="示例 inventory 提醒不能作为该可见区域的化学身份。",
    )
    result = to_fact(facts, obs)
    stored = result["storage_observations"][0]
    assert facts == original
    assert result["inventory"] == original["inventory"]
    assert stored["subject_instance_ids"] == []
    assert stored["identity_verified"] is False
    assert stored["hazard_class"] is None
    assert stored["inventory_id"] is None


def test_label_only_facts_are_preserved_with_empty_storage_axis():
    facts = {"reagent_checks": [{"check_type": "label", "label_status": "missing"}]}
    result = to_fact(facts, [])
    assert result["reagent_checks"] == facts["reagent_checks"]
    assert result["storage_observations"] == []


@pytest.mark.parametrize("overrides", [
    {"source": "vlm"},
    {"check_type": "label"},
    {"source_image": "other.jpg"},
    {"confidence": 1.1},
])
def test_fact_adapter_rejects_untrusted_observation(overrides):
    obs = make_observation(**overrides)
    with pytest.raises(SidecarError):
        to_fact({}, obs)


def test_fact_adapter_rejects_arbitrary_observation_id():
    obs = make_observation()
    obs["observation_id"] = "obs_arbitrary"
    with pytest.raises(SidecarError, match="deterministic"):
        to_fact({}, obs)


def test_fact_adapter_rejects_duplicate_observation_ids():
    obs = make_observation()
    with pytest.raises(SidecarError, match="duplicate observation_id"):
        to_fact({}, [obs, copy.deepcopy(obs)])


def test_fact_adapter_rejects_explicit_none_for_facts_instead_of_resetting():
    facts = {"source_image": "frame.jpg", "items": [{"id": "keep"}]}
    with pytest.raises(SidecarError, match="observations is required"):
        to_fact(facts, None)


def test_fact_adapter_rejects_unknown_zone_location():
    obs = make_observation(zone={"location": "unknown", "bbox_xyxy": [1, 2, 30, 40]})
    with pytest.raises(SidecarError, match="visible region"):
        to_fact({}, obs)


def test_fact_adapter_rejects_facts_source_image_mismatch():
    obs = make_observation()
    with pytest.raises(SidecarError, match="facts.source_image"):
        to_fact({"source_image": "actual.jpg", "items": []}, obs)


def test_fact_adapter_valid_input_is_deep_copied_and_only_adds_storage_axis():
    obs = make_observation()
    original_obs = copy.deepcopy(obs)
    facts = {"source_image": "frame.jpg", "items": [{"id": "keep"}]}
    original_facts = copy.deepcopy(facts)
    result = to_fact(facts, [obs])
    assert facts == original_facts
    assert obs == original_obs
    assert result["items"] == facts["items"]
    assert result["storage_observations"][0]["observation_id"] == obs["observation_id"]


@pytest.mark.parametrize("location", ["unknown area", "未知区域", "N/A", "看不清"])
def test_semantically_unknown_location_is_rejected(location):
    obs = make_observation(zone={"location": location, "bbox_xyxy": [1, 2, 30, 40]})
    with pytest.raises(SidecarError, match="visible region"):
        to_fact({}, obs)


def test_blank_source_image_is_rejected():
    obs = make_observation(source_image=" ")
    with pytest.raises(SidecarError, match="source_image"):
        to_fact({}, obs)


def test_source_image_is_stripped_before_binding():
    obs = make_observation(source_image=" frame.jpg ")
    result = to_fact({}, obs)
    assert result["storage_observations"][0]["source_image"] == "frame.jpg"


def test_integer_and_float_bbox_have_same_deterministic_id():
    integer_zone = {"location": "下层", "bbox_xyxy": [120, 300, 520, 610]}
    float_zone = {"location": "下层", "bbox_xyxy": [120.0, 300.0, 520.0, 610.0]}
    assert observation_id(IMAGE_SHA, integer_zone, []) == observation_id(IMAGE_SHA, float_zone, [])


def test_duplicate_observation_with_int_and_float_bbox_is_rejected():
    first = make_observation()
    second = make_observation(zone={"location": "下层中部", "bbox_xyxy": [120.0, 300.0, 520.0, 610.0]})
    with pytest.raises(SidecarError, match="duplicate observation_id"):
        to_fact({}, [first, second])


@pytest.mark.parametrize("field", ["spill_or_obstruction", "status", "unexpected_flag"])
def test_unknown_observation_fields_are_rejected(field):
    obs = make_observation(**{field: True})
    with pytest.raises(SidecarError, match="unsupported observation fields"):
        to_fact({}, obs)

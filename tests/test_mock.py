from src import mock


def test_mock_objects_validate():
    b, a = mock.mock_audit("before"), mock.mock_audit("after")
    assert b.score.score < a.score.score
    assert b.choose_diagnosis and a.choose_diagnosis is None
    assert len(b.choose_verification.runs) == 3 * 6 * 5
    assert mock.mock_verify().score_after > mock.mock_verify().score_before
    assert mock.mock_fix_pack().fixes and mock.mock_reasons() and mock.mock_tasks() and mock.mock_template()

from unittest.mock import Mock

from scripts.check_access import MODELS, check_access


def test_check_access_invokes_each_model_and_prints_success(capsys):
    client = Mock()

    check_access(client)

    assert [item.kwargs["modelId"] for item in client.converse.call_args_list] == [
        model_id for _, model_id in MODELS
    ]
    assert capsys.readouterr().out.splitlines() == [f"{name}: OK" for name, _ in MODELS]

try:
    from openenv.core.env_server.http_server import create_app
except ImportError as e:
    raise ImportError("pip install 'openenv-core[core]>=0.2.2'") from e

try:
    from ..models import SupportDeskAction, SupportDeskObservation
    from .support_desk_environment import SupportDeskEnvironment
except ImportError:
    from models import SupportDeskAction, SupportDeskObservation
    from server.support_desk_environment import SupportDeskEnvironment

app = create_app(
    SupportDeskEnvironment,
    SupportDeskAction,
    SupportDeskObservation,
    env_name="support_desk_env",
    max_concurrent_envs=4,
)


def main() -> None:
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(app, host="0.0.0.0", port=args.port)


if __name__ == "__main__":
    main()

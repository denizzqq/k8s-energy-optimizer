"""Forwarding module: the model now lives in optimizer/bayesian_network.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "optimizer"))
from bayesian_network import *  # noqa: E402,F401,F403

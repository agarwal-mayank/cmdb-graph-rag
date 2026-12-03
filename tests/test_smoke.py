import networkx as nx

from cmdb_graph_rag import main


def test_main_prints_greeting(capsys):
    main()
    assert "cmdb-graph-rag" in capsys.readouterr().out


def test_networkx_is_installed():
    graph = nx.DiGraph()
    graph.add_edge("app", "db", type="depends_on")
    assert list(graph.successors("app")) == ["db"]

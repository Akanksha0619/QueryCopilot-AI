from .nodes import Dependencies, Nodes
from .routing import END, ENTRY, edges
from .state import AgentState


def build_graph(deps: Dependencies, max_retries: int, checkpointer=None):
    from langgraph.graph import END as LANGGRAPH_END
    from langgraph.graph import START, StateGraph

    graph = StateGraph(AgentState)
    for name, node in Nodes(deps).all().items():
        graph.add_node(name, node)
    graph.add_edge(START, ENTRY)
    for source, (router, targets) in edges(max_retries).items():
        mapping = {t: LANGGRAPH_END if t == END else t for t in targets}
        graph.add_conditional_edges(source, router, mapping)
    return graph.compile(checkpointer=checkpointer)



def test_grid_cell_numbers_are_replaced_by_a_plot_of_that_cell_and_by_the_hinge_plot_first():
    from farmanach.desk.run import plot_names, with_plot_names

    plots = [{"plot_id": "2023-1", "cell_id": 372018810}, {"plot_id": "2023-9", "cell_id": 372018810}, {"plot_id": "2023-5", "cell_id": 372018811}]
    names = plot_names(plots, "2023-9")
    assert names == {"372018810": "2023-9", "372018811": "2023-5"}
    assert with_plot_names("Le SWI de la parcelle 372018810 est de 0,439.", names) == "Le SWI de la parcelle 2023-9 est de 0,439."

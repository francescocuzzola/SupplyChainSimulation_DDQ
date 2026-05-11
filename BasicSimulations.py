from ConfigurationModel import TIME_STEP_SIM
from itertools import cycle
from numpy import linspace, array

# Runge Kutta implementation
def rkn(x_0_matrix, fx_list, hs): 

    # COMPUTATION OF k1
    states_derivatives_matrix = fx_list[0]()
    k1 = states_derivatives_matrix * hs

    # COMPUTATION OF k2
    x_k_matrix = x_0_matrix + k1 * 0.5
    x_k_matrix = fx_list[2](x_k_matrix)
    fx_list[1](x_k_matrix[0], x_k_matrix[1], x_k_matrix[2])
    states_derivatives_matrix = fx_list[0]()
    k2_matrix = states_derivatives_matrix * hs

    # COMPUTATION OF k3
    x_k_matrix = x_0_matrix + k2_matrix * 0.5
    x_k_matrix = fx_list[2](x_k_matrix)
    fx_list[1](x_k_matrix[0], x_k_matrix[1], x_k_matrix[2])
    states_derivatives_matrix = fx_list[0]()
    k3_matrix = states_derivatives_matrix * hs

    # COMPUTATION OF k4
    x_k_matrix = x_0_matrix + k3_matrix
    x_k_matrix = fx_list[2](x_k_matrix)
    fx_list[1](x_k_matrix[0], x_k_matrix[1], x_k_matrix[2])
    states_derivatives_matrix = fx_list[0]()
    k4_matrix = states_derivatives_matrix * hs

    # COMPUTATION OF THE NEW STATES
    x_new_matrix = x_0_matrix + (k1 + 2 * (k2_matrix + k3_matrix) + k4_matrix) / 6

    return x_new_matrix

# PID control law implemented
def pid(sp, pv, integral, k_p, k_i, k_d, limit_pid_min, limit_pid_max, time_step):
    integral = integral + time_step * (sp - pv)

    proportional_part = k_p * (sp - pv)
    integral_part = k_i * integral
    derivative_part = k_d * (sp - pv) / TIME_STEP_SIM

    output = proportional_part + integral_part + derivative_part
    if output < limit_pid_min:
        output = limit_pid_min
    elif output > limit_pid_max:
        output = limit_pid_max
    return output, integral
